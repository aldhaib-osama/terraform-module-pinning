import os
import tempfile
import unittest

from terraform_module_pinning import audit_file, classify, scan, split_blocks


def write(folder, name, text):
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


class BlockTests(unittest.TestCase):
    def test_splits_two_blocks(self):
        text = ('module "a" {\n  source = "x"\n}\n\n'
                'module "b" {\n  source = "y"\n}\n')
        blocks = list(split_blocks(text))
        self.assertEqual([name for name, _ in blocks], ["a", "b"])

    def test_nested_braces_do_not_end_block_early(self):
        text = ('module "a" {\n  source = "x"\n'
                '  tags = {\n    env = "prod"\n  }\n}\n'
                'module "b" {\n  source = "y"\n}\n')
        blocks = dict(split_blocks(text))
        self.assertIn("tags", blocks["a"])


class ClassifyTests(unittest.TestCase):
    def test_registry_without_version(self):
        self.assertEqual(classify("terraform-aws-modules/vpc/aws", None)[0],
                         "unpinned-registry-module")

    def test_exact_version_is_clean(self):
        self.assertIsNone(classify("terraform-aws-modules/vpc/aws", "5.1.2"))

    def test_range_constraint_is_low(self):
        result = classify("terraform-aws-modules/vpc/aws", ">= 5.0")
        self.assertEqual(result[0], "floating-version-constraint")
        self.assertEqual(result[1], "low")

    def test_git_without_ref(self):
        result = classify("git::https://example.com/mod.git", None)
        self.assertEqual(result[0], "unpinned-git-source")
        self.assertEqual(result[1], "high")

    def test_git_with_ref_is_clean(self):
        self.assertIsNone(classify(
            "git::https://example.com/mod.git?ref=v1.2.3", None))

    def test_http_source_flagged(self):
        self.assertEqual(classify("https://example.com/mod.zip", None)[0],
                         "unpinned-http-source")

    def test_local_path_is_low(self):
        result = classify("../modules/network", None)
        self.assertEqual(result[0], "local-path-source")
        self.assertEqual(result[1], "low")


class AuditTests(unittest.TestCase):
    def test_unpinned_registry_module_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write(folder, "main.tf",
                         'module "vpc" {\n  source = "terraform-aws-modules/vpc/aws"\n}\n')
            findings = audit_file(path)
        self.assertEqual(findings[0]["type"], "unpinned-registry-module")
        self.assertEqual(findings[0]["module"], "vpc")

    def test_pinned_modules_produce_no_findings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write(folder, "main.tf",
                         'module "vpc" {\n  source = "terraform-aws-modules/vpc/aws"\n'
                         '  version = "5.1.2"\n}\n')
            self.assertEqual(audit_file(path), [])

    def test_missing_source_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write(folder, "main.tf", 'module "broken" {\n}\n')
            findings = audit_file(path)
        self.assertEqual(findings[0]["type"], "missing-source")

    def test_multiple_findings_in_one_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write(folder, "main.tf",
                         'module "a" {\n  source = "git::https://example.com/a.git"\n}\n'
                         'module "b" {\n  source = "terraform-aws-modules/s3-bucket/aws"\n}\n')
            findings = audit_file(path)
        self.assertEqual(len(findings), 2)


class ScanTests(unittest.TestCase):
    def test_counts_tf_files_only(self):
        with tempfile.TemporaryDirectory() as folder:
            write(folder, "main.tf", 'module "a" {\n  source = "../m"\n}\n')
            write(folder, "notes.txt", "ignore me")
            report = scan(folder)
        self.assertEqual(report["files_scanned"], 1)

    def test_terraform_dir_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            write(folder, ".terraform/modules/x.tf",
                  'module "a" {\n  source = "git::https://example.com/a.git"\n}\n')
            report = scan(folder)
        self.assertEqual(report["findings"], [])

    def test_clean_tree(self):
        with tempfile.TemporaryDirectory() as folder:
            write(folder, "main.tf",
                  'module "vpc" {\n  source = "terraform-aws-modules/vpc/aws"\n'
                  '  version = "5.1.2"\n}\n')
            self.assertEqual(scan(folder)["findings"], [])


if __name__ == "__main__":
    unittest.main()
