# Biên bản nghiệm thu Phase 2

**Ngày đối chiếu** 13/12/2026, giờ Việt Nam (ICT). **Trạng thái** Chờ TV1 và TV2 ký. Gate 1B, Gate 1C và Gate 2 Platform đã được nghiệm thu ở các mốc trước. TV2 xác nhận Batch TV2-2B đạt qua Ingress. Bảng này ghi nhận bằng chứng để hai thành viên đối chiếu trước khi đóng Phase 2.

## Checklist A01–A15

| Mục | Kết quả kỹ thuật | Bằng chứng |
|---|---|---|
| A01 | Đạt | `terraform fmt -check -recursive` và `terraform validate -no-color` exit 0 cho `bootstrap/`, `bootstrap/existing-bucket/` và `terraform/`. Terraform 1.16.6, AWS provider 6.73.0. |
| A02 | Đạt theo nghiệm thu Gate 1B/1C | Recovery 1 Forget, 2 Import, 1 Create. Backend S3 đọc/ghi state, AES256 và versioning đã được xác minh. Native locking và lock contention đã kiểm chứng. Gate 1C đọc lại 49 managed resources. Plan closeout giữ nguyên Version ID và tự giải phóng lock. |
| A03 | Đạt theo hậu kiểm Gate 1C | VPC, bốn subnet trong hai AZ, IGW và route tables khớp Plan. |
| A04 | Đạt | Bốn rule inbound Worker chỉ tham chiếu SG. Gate 2 kiểm chứng Worker → RDS TCP 5432 kết nối thành công, Server và Harbor timeout theo thiết kế. |
| A05 | Đạt theo hậu kiểm Gate 1C | Ba EC2 chạy trước Safe-Stop, IMDSv2 bắt buộc, hai EIP đúng association. Root EBS và data volume Harbor mã hóa. |
| A06 | Đạt | RDS PostgreSQL 16.16, `songs_db`, private và encrypted. Hậu kiểm AWS trước Safe-Stop xác nhận `rds.force_ssl=1`, parameter group `in-sync`. |
| A07 | Đạt | Gate 2 chạy lại playbook cho cả ba node với `changed=0`, `failed=0`. Closeout chạy lại syntax-check, 3 inventory tests và 6 regression tests đều exit 0. |
| A08 | Đạt | Harbor v2.15.5 qua HTTPS và CA dự án. Gate 2 push/pull thành công. API xác nhận artifact ứng dụng đúng digest trong project `lab` trước Safe-Stop. |
| A09 | Đạt | AWS DescribeSecurityGroupRules exit 0, không có inbound IPv4/IPv6 từ Internet. K3s Server và Worker đều Ready. Traefik ServiceLB chỉ chạy trên Server. |
| A10 | Đạt theo Batch TV2-2A | Job migration và Pod API pull đúng repo digest trên `k3s-worker`. Đã xác minh qua CRI và Pod events. |
| A11 | Đạt theo Batch TV2-2A | Job `song-migrate-tv2-2a-72b0ffd1-01` Complete, Alembic head `750af730f01c`. `public.song` và `public.alembic_version` tồn tại, CRUD của `songs_app` được kiểm chứng bằng DSN TLS `verify-full`. |
| A12 | Đạt theo TV2 | TLS 1.3 với `TV2_INGRESS_CA.crt`, `/health/live` và `/health/ready` HTTP 200, full CRUD qua `smoke.py`. |
| A13 | Đạt theo TV2 | Bản ghi ID 2 còn sau khi Pod `song-api-996cfffc5-wlh29` được thay bằng `song-api-996cfffc5-pqjcx` trên `k3s-worker`. Pod mới Ready được TV1 kiểm tra lại. TV2 đã DELETE và xác nhận GET trả 404. |
| A14 | PARTIAL, cần quyết định của TV1 và TV2 | Plan exit 2, `0 to add, 1 to change, 0 to destroy`, không có Replace. Đề xuất duy nhất là đổi `apply_method` của `rds.force_ssl` từ `pending-reboot` sang `immediate`, giá trị `1` ở cả hai phía. Xem đối chiếu bên dưới. |
| A15 | Đạt cho Safe-Stop | Learner Lab hiển thị `Used $1.30 of $50` theo người vận hành trước khi dừng, khi đó còn khoảng 3 giờ. Ba EC2 và RDS đều `stopped` tại 16:37:03 ngày 13/12/2026 ICT. RDS `AutomaticRestartTime` là 16:36:53 ngày 20/12/2026 ICT. |

Bằng chứng live được lưu tại thư mục [evidence](docs/phase2/evidence/). Hồ sơ trước đó gồm `GATE1B_CLOSEOUT_AND_GATE1C_PLAN_REPORT.md`, `GATE1C_INFRASTRUCTURE_APPLY_REPORT.md`, `GATE2_PLATFORM_DEPLOYMENT_REPORT.md` và `TV2_2A_DEPLOYMENT_REPORT.md`. Các thông tin riêng phục vụ vận hành giữ tại controller TV1.

## Harbor và A09

- [Worker Security Group](docs/phase2/evidence/A09_WORKER_SG_RULES.json) ghi đủ bốn inbound rule. Ba rule từ Server gồm TCP 22, TCP 10250 và UDP 8472. TCP 9100 tham chiếu chính Worker SG. Rule `0.0.0.0/0` là egress.
- [K3s runtime](docs/phase2/evidence/A09_K3S_RUNTIME.json) ghi hai node Ready, Traefik ServiceLB trên Server và Pod thay thế trên Worker.
- [Harbor artifact API](docs/phase2/evidence/HARBOR_ARTIFACT.json) trả HTTP 200 qua CA dự án. Digest ứng dụng là `sha256:cdb942e51c8e2aa6504035306078adcb5b34060c9ca5f3a848f9d1dd6a5cf5e7`. [Ảnh UI Harbor](docs/phase2/evidence/HARBOR_LAB_ARTIFACT.png) ghi project `lab`, repo `song-management` và digest rút gọn `sha256:cdb942e5`. Ảnh chụp từ UI thật qua relay loopback, với TLS hostname và CA xác thực ở kết nối lên Harbor.

## A14 — Terraform Plan sau triển khai

- [Bằng chứng Plan đã lọc](docs/phase2/evidence/A14_TERRAFORM_DRIFT.json) phân biệt 11 chênh lệch ghi nhận khi refresh và một hành động Terraform đề xuất. Plan và `terraform show -json` lần lượt exit 2 và 0. Plan thực hiện trước Safe-Stop, giữ `use_lockfile=true`. S3 state vẫn AES256, Version ID giữ nguyên, HEAD lock sau Plan trả HTTP 404.
- AWS xác nhận `rds.force_ssl=1`, `apply_method=pending-reboot` và DB parameter group `in-sync`. Plan đề xuất phương thức áp dụng `immediate` với cùng giá trị. Chưa Apply. TV1 và TV2 cần chấp nhận chênh lệch đã giải thích hoặc thống nhất sửa source trong một vòng riêng trước khi đánh dấu A14 đạt.
- Plan nhị phân giữ trong vùng bảo vệ ngoài Git. Tệp JSON chỉ chứa địa chỉ tài nguyên, loại hành động, tên thuộc tính và giá trị SSL cần đối chiếu.

## A15 — Chi phí và Safe-Stop

- [Bằng chứng Safe-Stop](docs/phase2/evidence/A15_SAFE_STOP.json) ghi thời điểm, exit codes và trạng thái AWS. `ec2 stop-instances` và `rds stop-db-instance` cùng exit 0. Sau khi dừng, RDS báo `AutomaticRestartTime=2026-12-20T09:36:53.077000+00:00`, tương ứng 16:36:53 ngày 20/12/2026 ICT. Giờ ghi nhận `stopped` là mốc quan sát qua AWS API. Chi phí sau mốc hiển thị trên giao diện Lab chưa được xác minh.
- Dự toán trong [cost-budget.md](docs/phase2/cost-budget.md) là $11.43–$11.93 cho 10 ngày khi các đợt dừng dưới 168 giờ. Kịch bản dừng liên tục 220 giờ là $12.37–$12.87. EBS, EIP, storage RDS và S3 vẫn có thể phát sinh chi phí sau khi dừng. [AWS RDS Stop](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_StopInstance.html) · [AWS EC2 Stop](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/Stop_Start.html)

## Xác nhận

| Thành viên | Xác nhận | Ngày |
|---|---|---|
| TV1 | Chờ ký | |
| TV2 | Chờ ký | |
