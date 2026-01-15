#!/bin/bash
echo "Creating S3 bucket 'harmonization'..."
awslocal s3 mb s3://harmonization
echo "Bucket created successfully!"
awslocal s3 ls
