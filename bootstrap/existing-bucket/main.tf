terraform {
  required_version = "= 1.16.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.73.0"
    }
  }
}

variable "lab_account_id" {
  type        = string
  description = "ID của account Learner Lab sở hữu bucket, lấy từ STS trước khi lập Plan."

  validation {
    condition     = can(regex("^[0-9]{12}$", var.lab_account_id))
    error_message = "lab_account_id phải là AWS account ID gồm 12 chữ số."
  }
}

locals {
  aws_region  = "us-east-1"
  bucket_name = "devops-lab-tfstate-us-east-1"
  bucket = one([
    for bucket in data.aws_s3_buckets.tfstate.buckets : bucket
    if bucket.name == local.bucket_name && bucket.bucket_region == local.aws_region
  ])
}

provider "aws" {
  region              = local.aws_region
  allowed_account_ids = [var.lab_account_id]
}

data "aws_s3_buckets" "tfstate" {
  bucket_region = local.aws_region
  prefix        = local.bucket_name

  lifecycle {
    postcondition {
      condition = anytrue([
        for bucket in self.buckets : bucket.name == local.bucket_name && bucket.bucket_region == local.aws_region
      ])
      error_message = "Bucket state phải tồn tại trong đúng account Learner Lab và region us-east-1."
    }
  }
}

# Chuyển quyền quản lý vòng đời bucket ra khỏi Terraform sau khi duyệt Recovery Apply.
removed {
  from = aws_s3_bucket.tfstate

  lifecycle {
    destroy = false
  }
}

resource "aws_s3_bucket_versioning" "tfstate" {
  bucket = local.bucket.name

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "tfstate" {
  bucket = local.bucket.name

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

import {
  to = aws_s3_bucket_server_side_encryption_configuration.tfstate
  id = local.bucket_name
}

resource "aws_s3_bucket_public_access_block" "tfstate" {
  bucket                  = local.bucket.name
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

import {
  to = aws_s3_bucket_public_access_block.tfstate
  id = local.bucket_name
}

output "tfstate_bucket_name" {
  value = local.bucket.name
}

output "tfstate_bucket_arn" {
  value = "arn:aws:s3:::${local.bucket.name}"
}
