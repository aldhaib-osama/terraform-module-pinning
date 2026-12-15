# Fictional example: a mix of pinned and unpinned module sources.

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.1.2"

  name = "demo"
  cidr = "10.0.0.0/16"
}

module "bucket" {
  source = "terraform-aws-modules/s3-bucket/aws"

  bucket = "demo-bucket"
}

module "shared_network" {
  source = "git::https://example.com/platform-modules.git//network"
}

module "logging" {
  source = "../modules/logging"
}
