# P2-05 — BIÊN BẢN REVIEW TERRAFORM PLAN VÀ KIỂM CHỨNG APPLY (GATE 1)

> **Dự án:** Tự động hóa triển khai ứng dụng 2-Tier theo DevSecOps/GitOps trên AWS  
> **Người thực hiện:** Thành viên 1 (Cloud Infrastructure & Platform Engineer)  
> **Người review & chấp thuận:** Thành viên 2 (Application & DevSecOps Engineer)  
> **Ngày lập:** 22/11/2026  
> **Tài liệu tham chiếu:** `PHASE2.md` v1.0, Work Package P2-05 (Gate 1)  
> **Trạng thái:** Gate 1C Infrastructure Apply `PASS`. Hậu kiểm AWS và remote state đã hoàn tất.

---

## 1. Kết Quả Khởi Tạo S3 Remote State (`bootstrap/`)

| Hạng mục S3 State Bucket | Cấu hình thực tế | Trạng thái AWS Runtime |
|---|---|---|
| **Tên Bucket S3** | `devops-lab-tfstate-us-east-1` | Bucket hiện hữu do nhóm vận hành quản lý vòng đời |
| **Khu vực (Region)** | `us-east-1` | Đã xác minh trên AWS |
| **Versioning** | `Enabled` (bảo vệ lịch sử và rollback state) | Đã xác minh `Enabled`; `PutBucketVersioning` thành công |
| **Mã hóa (SSE)** | `AES256` (SSE-S3, tối ưu chi phí) | Đã import và xác minh `AES256`, `BucketKeyEnabled=false`, chặn `SSE-C` |
| **Public Access Block** | Cả bốn cờ bảo vệ bật | Đã import và xác minh cả bốn cờ |
| **State Locking** | S3 Native Locking (`use_lockfile = true`) | Phiên thứ nhất giữ khóa, phiên thứ hai bị chặn, Terraform tự giải phóng khóa |

Gate 1B.3-R1 Recovery Apply `PASS / ACCEPTED`: 1 Forget, 2 Import, 1 Create, 0 Update/Delete/Replace. SCP vẫn chặn API đọc Object Lock trên luồng bucket cũ. [Cấu hình phục hồi](../../bootstrap/existing-bucket/README.md) quản lý ba cấu hình riêng, còn nhóm vận hành chịu trách nhiệm vòng đời bucket. Bootstrap state local và hai backup trước Recovery giữ ngoài Git. Gate 1B đã xác minh S3 backend trên workspace `default` và native locking thực tế. Terraform tạo `.tflock`, phiên thứ hai bị chặn, và Terraform tự giải phóng khóa. State key `infrastructure/terraform.tfstate` chưa có object. Kiểm chứng đọc/ghi, version ID, mã hóa và tính toàn vẹn của object state được hoãn đến khi Terraform ghi state thật. Infrastructure Apply cần được duyệt riêng.

---

## 2. Tiêu chí review `terraform plan` (Dành cho TV1 và TV2)

> [!IMPORTANT]
> **Cam kết an toàn Gate 1:** Không chạy `terraform apply` cho đến khi toàn bộ các tiêu chí trong bảng dưới đây được cả 2 thành viên đối chiếu và ký nhận `APPROVED`.
>
> Không dùng `-lock=false` khi chạy Terraform, kể cả Recovery Plan. Giữ khóa mặc định và dừng để xác minh nếu state đang bị khóa.

Gate 1C Infrastructure Apply đã hoàn tất với 49 Create, 0 Update, 0 Delete. Hậu kiểm AWS đạt. Deferred verification của Gate 1B đã hoàn tất. Terraform đọc được 49 managed resources từ `infrastructure/terraform.tfstate` trên workspace `default`. Đã kiểm chứng version ID, SSE-S3 AES256, lineage, serial và lock tự giải phóng. Xem `GATE1C_INFRASTRUCTURE_APPLY_REPORT.md`.

Với RDS đang tồn tại, xác minh `DBName` trên AWS, xác nhận database đích qua PostgreSQL và đánh giá tác động lên dữ liệu trước khi thực hiện thay đổi. `songs_db` là mặc định khi tạo mới. Dừng nếu Plan yêu cầu thay thế RDS để đổi `db_name`, vì cấu hình Lab hiện bỏ qua final snapshot. [Đánh giá và contract RDS](09-rds-connection-handover.md)

| Tiêu chí kỹ thuật | Cấu hình cần đối chiếu | Kết quả từ Plan | TV2 Review |
|---|---|---|---|
| **Hành động Terraform** | Ghi số lượng add/change/destroy và các hành động replace từ Plan thực tế | `TBD` | `[ ]` |
| **VPC & Subnets** | CIDR `10.0.0.0/16`, 2 Public + 2 Private DB subnets | `TBD` | `[ ]` |
| **Phân bổ AZ** | `us-east-1a` và `us-east-1b` | `TBD` | `[ ]` |
| **NAT Gateway** | Không có tài nguyên `aws_nat_gateway` | `TBD` | `[ ]` |
| **EC2 Harbor** | `t3.medium`, 20GB root gp3, EIP gắn kèm | `TBD` | `[ ]` |
| **Harbor Dedicated EBS** | **60GB gp3** (`aws_ebs_volume.harbor_data`), `encrypted = true`, gắn `/dev/xvdf` | `TBD` | `[ ]` |
| **EC2 K3s Server** | `t3.medium`, 20GB root gp3, EIP gắn kèm | `TBD` | `[ ]` |
| **EC2 K3s Worker** | `t3.large`, 30GB root gp3, Public IP egress | `TBD` | `[ ]` |
| **EC2 hardening** | Cả ba EC2 có root EBS mã hóa và `http_tokens = "required"` | `TBD` | `[ ]` |
| **IAM Instance Profile** | Cấu hình `LabInstanceProfile` trên cả ba EC2. Kết nối SSM cần kiểm chứng riêng theo ADR-07. | `TBD` | `[ ]` |
| **RDS PostgreSQL 16** | `db.t3.micro`, 20 GiB gp3, PG `16.16`, `storage_encrypted = true`, `rds.force_ssl = 1`. Kiểm tra database đích `songs_db` và hành động replace nếu instance đã tồn tại. | `TBD` | `[ ]` |
| **RDS Private Isolation** | **`publicly_accessible = false`** | `TBD` | `[ ]` |
| **RDS DB Subnet Group** | Bao phủ 2 AZ (`us-east-1a` và `us-east-1b`) | `TBD` | `[ ]` |
| **Worker Inbound** | Không có ingress từ `0.0.0.0/0` và không mở dải NodePort | `TBD` | `[ ]` |
| **RDS Inbound Chaining** | Port 5432 chỉ mở cho `sg-k3s-worker` | `TBD` | `[ ]` |
| **Admin Access (SSH/API)** | Kết nối quản trị từ Internet qua port 22/6443 giới hạn theo `my_ip_cidr` | `TBD` | `[ ]` |
| **Bảo mật Secrets** | `db_password` và các endpoints là `sensitive` | `TBD` | `[ ]` |

---

## 3. Nhật ký Infrastructure Apply

- **Trạng thái** `PASS`
- **Thời gian** 13:46:34 đến 13:53:14 ngày 12/12/2026, giờ Việt Nam.
- **Exit code** `0`
- Gate 1C Infrastructure Apply đã hoàn tất với 49 Create, 0 Update, 0 Delete. Hậu kiểm AWS đạt. Deferred verification của Gate 1B đã hoàn tất. Terraform đọc được 49 managed resources từ `infrastructure/terraform.tfstate` trên workspace `default`. Đã kiểm chứng version ID, SSE-S3 AES256, lineage, serial và lock tự giải phóng.
- Inventory sinh từ Terraform outputs được lưu ngoài Git. Syntax-check offline đã đạt với collection hiện có. Trước deployment cần cung cấp khóa vockey ở controller, khớp collection pin và chuẩn bị bí mật Harbor qua Vault.
- Bằng chứng chi tiết trong `GATE1C_INFRASTRUCTURE_APPLY_REPORT.md`.

---

## 4. Biên Bản Kiểm Chứng Tài Nguyên Thật Bằng AWS CLI (Read-Only)

```powershell
# 1. Kiểm tra 3 EC2 Instances đang ở trạng thái 'running'
aws ec2 describe-instances --filters "Name=tag:Project,Values=devops-2tier" "Name=instance-state-name,Values=running" --query "Reservations[*].Instances[*].{ID:InstanceId,Type:InstanceType,Role:Tags[?Key=='Role'].Value|[0],PublicIP:PublicIpAddress,PrivateIP:PrivateIpAddress,State:State.Name,MetadataTokens:MetadataOptions.HttpTokens}" --output table

# 2. Kiểm tra mã hóa các root EBS và EBS 60GB đã gắn vào EC2 Harbor
aws ec2 describe-volumes --filters "Name=tag:Project,Values=devops-2tier" --query "Volumes[*].{VolumeId:VolumeId,Size:Size,Type:VolumeType,State:State,Encrypted:Encrypted,InstanceId:Attachments[0].InstanceId}" --output table

# 3. Kiểm tra RDS Instance available và KHÔNG public
aws rds describe-db-instances --db-instance-identifier devops-2tier-rds --query "DBInstances[*].{DBId:DBInstanceIdentifier,Class:DBInstanceClass,Engine:Engine,Version:EngineVersion,Status:DBInstanceStatus,PubliclyAccessible:PubliclyAccessible,StorageEncrypted:StorageEncrypted,Endpoint:Endpoint.Address}" --output table

# 4. Kiểm tra 2 Elastic IPs đã gắn thành công
aws ec2 describe-addresses --filters "Name=tag:Project,Values=devops-2tier" --query "Addresses[*].{PublicIp:PublicIp,AllocationId:AllocationId,InstanceId:InstanceId}" --output table
```

---

## 5. Kết Luận Gate 1

- Gate 1C Infrastructure Apply **`PASS`**.
- TV2 đã nghiệm thu saved Plan. Người dùng đã phê duyệt đúng SHA-256 trong báo cáo.
