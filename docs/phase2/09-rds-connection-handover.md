# RDS Connection Handover Audit — Phase 2

**Ngày kiểm tra** 05/12/2026 · **Cập nhật quyết định** 06/12/2026 · **Bàn giao** TV1 → TV2

**Kết quả tổng thể — PARTIAL.** Tên database production đã chốt là **`songs_db`** cho cả Backend và Migration Job. Terraform dùng tên này làm mặc định khi tạo RDS mới. Lần kiểm tra AWS STS read-only ngày 06/12/2026 vẫn trả `ExpiredToken`, nên hiện trạng AWS chưa xác minh. Nguồn audit là IaC tại `9cae443` cùng thay đổi local và contract TV2 tại `4f8ac10`.

**Gate 1A ngày 12/12/2026.** AWS RDS xác nhận offering PostgreSQL `16.16` cho `db.t3.micro`, gp3 mã hóa 20 GiB ở `us-east-1a` và `us-east-1b`. Terraform ghim `16.16` cho RDS mới. Trạng thái instance, endpoint, CA và grants vẫn cần xác minh khi bàn giao kết nối.

## Kết quả audit 05–06/12/2026 và cấu hình hiện hành

`PASS` có bằng chứng xác thực trong phạm vi ghi rõ. `PARTIAL` có bằng chứng từ một phần nguồn. `BLOCKED` có trở ngại ngăn kiểm tra. `NOT VERIFIED` chưa có bằng chứng cho giá trị hoặc trạng thái.

| Thuộc tính | Giá trị thực tế | Trạng thái |
| --- | --- | --- |
| RDS status | Chưa đọc được `DBInstanceStatus`. Identifier mặc định theo IaC là `devops-2tier-rds`. | **BLOCKED** — phiên AWS hết hạn |
| Engine version | IaC ghim `postgres` `16.16` và bật tự nâng minor. Offering của pin mới đã được kiểm tra tại Gate 1A. | **PARTIAL** — chưa xác minh phiên bản trên instance |
| Database name | Production và mặc định Terraform cho RDS mới là `songs_db`. Chưa xác minh database thực tế. | **PARTIAL** — đã chốt contract |
| Endpoint | Chưa xác minh FQDN thực tế. Root output `rds_address` trỏ tới hostname, còn `rds_endpoint` là `host:port`. | **BLOCKED** — phiên AWS hết hạn |
| Port | Chưa xác minh runtime. Contract và SG dùng TCP `5432`. Module để RDS chọn port mặc định của PostgreSQL. | **PARTIAL** — đã xác nhận thiết kế |
| Region | Chưa xác minh region của instance. Provider nhận `var.aws_region`, mặc định và ví dụ đều là `us-east-1`. | **PARTIAL** — đã xác nhận giá trị mặc định |
| CA identifier | Chưa xác minh CA của instance. Module không ghim `ca_cert_identifier`. | **BLOCKED** — cần metadata AWS |
| Publicly accessible | Chưa xác minh runtime. IaC đặt `publicly_accessible = false`. | **PARTIAL** — đã xác nhận cấu hình |
| SSL enforcement | Chưa xác minh parameter group đang áp dụng. IaC gắn custom group `postgres16` với `rds.force_ssl = 1`. | **PARTIAL** — đã xác nhận cấu hình |
| Worker → RDS 5432 | Chưa có bằng chứng kết nối. IaC khai báo đúng một ingress vào SG RDS, TCP 5432 từ SG Worker, và egress IPv4 cho Worker. | **PARTIAL** — đã đối chiếu luồng thiết kế |
| Migrator role | Chưa xác minh đã provision hay chưa và chưa kiểm tra grants. TV2 khai báo Secret `song-db-migrator`. | **NOT VERIFIED** |
| Application role | Chưa xác minh đã provision hay chưa và chưa kiểm tra grants. TV2 khai báo Secret `song-db-app`. | **NOT VERIFIED** |

## Database name và Terraform outputs

- Root truyền `var.db_name` tới `aws_db_instance.postgres.db_name`. Default ở root, default ở module và file `terraform.tfvars.example` đều là `songs_db`. Input đã lưu cho một triển khai có thể ghi đè default. [Root inputs](../../terraform/variables.tf) · [Root wiring](../../terraform/main.tf) · [RDS module](../../terraform/modules/rds/main.tf)
- Root output `rds_db_name` lấy tên database khởi tạo từ output `db_name` của module RDS. Các output kết nối riêng gồm `rds_address` (FQDN), `rds_endpoint` (`host:port`) và `rds_port`. Audit chỉ đọc khai báo trong source. [Module outputs](../../terraform/modules/rds/outputs.tf) · [Root outputs](../../terraform/outputs.tf)
- Khi có quyền read-only, đối chiếu `DBName` từ `DescribeDBInstances` để biết tên khởi tạo. Xác minh `songs_db` hiện có qua catalog `pg_database` và dùng `current_database()` khi mở kết nối vào đúng DB. Trường `DBName` không liệt kê các database tạo sau khi provision. [AWS DBInstance API](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_DBInstance.html)
- Với provider AWS `6.73.0`, chênh lệch `db_name` trên instance đã được quản lý gây **thay thế RDS instance**. Cấu hình Lab hiện dùng `skip_final_snapshot = true`, nên thay thế có thể mất dữ liệu. Trước bất kỳ thay đổi nào trên AWS, xác minh trạng thái instance, sao lưu và tác động của Plan. Dừng nếu Plan đề xuất thay thế RDS hiện hữu để đổi tên database. [Schema provider AWS 6.73.0](https://github.com/hashicorp/terraform-provider-aws/blob/v6.73.0/internal/service/rds/instance.go#L219-L227)

## TLS và đường mạng

- Nếu instance được xác nhận ở `us-east-1`, dùng [PEM bundle chính thức cho us-east-1](https://truststore.pki.rds.amazonaws.com/us-east-1/us-east-1-bundle.pem). Đối chiếu `CACertificateIdentifier`, `Endpoint.Address`, `Endpoint.Port`, tên group gắn vào instance và `ParameterApplyStatus`. Đọc `rds.force_ssl` từ chính group đó. Khi có phiên SQL read-only được duyệt, có thể dùng `SHOW rds.force_ssl` để kiểm tra giá trị có hiệu lực. [AWS CA bundles](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html#UsingWithRDS.SSL.RegionCertificateBundles) · [RDS PostgreSQL TLS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html)
- `verify-full` dùng hostname RDS từ `Endpoint.Address` để kiểm tra tên máy chủ và CA chain. FQDN do AWS cấp là đầu vào phù hợp cho contract này. Kết quả hostname verification thực tế chờ kiểm thử bằng driver từ Worker. Giữ cấu hình TLS hiện tại của TV2. [RDS PostgreSQL TLS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html)
- Terraform đặt Worker và các subnet RDS trong cùng VPC, gắn SG Worker cho EC2 Worker và SG RDS cho DB. Ingress RDS tham chiếu đúng SG Worker, không có CIDR Internet trong rule PostgreSQL. Ở runtime cần đối chiếu **tất cả SG gắn vào RDS** và SG gắn vào Worker, sau đó kiểm tra TCP 5432 tới endpoint từ workload trên Worker. Hồ sơ Gate 1 trong repo vẫn ghi `NOT APPLIED`. [VPC](../../terraform/modules/vpc/main.tf) · [Security Groups](../../terraform/modules/security/main.tf) · [Gate 1](05-plan-and-apply.md)

Audit dùng các lệnh kiểm tra read-only. Không có thao tác apply, destroy, sửa tài nguyên, restart hoặc thay đổi database.

## Connection handover contract cho TV2

**Trạng thái — BLOCKED cho kết nối thực tế.** Tên DB đích đã chốt. Chỉ cấp `DATABASE_URL` sau khi xác minh `songs_db` có trên instance đích, cùng hostname, port, CA và hai role.

| Trường bàn giao | Contract |
| --- | --- |
| Engine và driver | PostgreSQL 16, SQLAlchemy `postgresql+asyncpg` |
| Host và port | Dùng FQDN chính thức từ `Endpoint.Address` và port từ `Endpoint.Port` đã xác minh. Port thiết kế là `5432`. |
| Database | `songs_db` cho cả Migrator và Application. Chờ bằng chứng runtime trước khi chạy Job hoặc Backend. |
| TLS | `PGSSLMODE=verify-full`, `PGSSLROOTCERT=/etc/rds-ca/ca-bundle.pem`. Mount read-only ConfigMap `rds-ca` với key `ca-bundle.pem` từ AWS bundle của region thực tế. |
| Migrator | `song-db-migrator` → key `DATABASE_URL`. Role riêng cần `CONNECT` tới DB, quyền dùng và tạo đối tượng trong schema đích `public`, quyền sở hữu hoặc quyền qua role sở hữu để sửa đối tượng hiện hữu, và quyền cập nhật bảng phiên bản Alembic. |
| Application | `song-db-app` → key `DATABASE_URL`. Role riêng cần `CONNECT`, `USAGE` trên schema `public`, `SELECT/INSERT/UPDATE/DELETE` trên `public.song`, `USAGE` trên sequence phục vụ INSERT nếu có, và `SELECT` trên `public.alembic_version`. |
| Vị trí workload | Cả hai workload chạy trên Worker đã duyệt và kết nối riêng qua TCP 5432. |

`appuser` trong Terraform là giá trị mặc định cho **RDS master username**. Khai báo đó không xác nhận hai role workload. Tên đăng nhập thực tế, grants và quyền hiệu lực của từng role vẫn cần bằng chứng read-only từ catalog PostgreSQL. Giá trị Secret và DSN đầy đủ được cấp qua kênh quản lý secret của nhóm, bên ngoài báo cáo.

## Cập nhật Gate 2 (12/12/2026)

AWS hiện xác nhận RDS private, PostgreSQL 16.16, database khởi tạo `songs_db`, TCP 5432 và CA `rds-ca-rsa2048-g1`. Gate 1C xác nhận `rds.force_ssl=1` ở trạng thái `in-sync`. Gate 2 kết nối TCP 5432 từ Worker thành công. Server và Harbor timeout theo chính sách SG. Handoff dùng hostname RDS thật, bundle chính thức us-east-1 và kiểm tra hostname TLS. Trạng thái role Migrator/Application và xác thực SQL bằng driver vẫn chờ kiểm tra ứng dụng. Kết quả audit ngày 06/12 phía trên là mốc lịch sử. Xem `GATE2_PLATFORM_DEPLOYMENT_REPORT.md`.

## Bàn giao tài khoản runtime TV2 (13/12/2026)

PostgreSQL 16.16 private, database `songs_db`, port 5432. Hai role `songs_migrator` và `songs_app` đăng nhập thành công từ đường Worker với TLS `verify-full`. AWS xác nhận `rds.force_ssl=1` và trạng thái `in-sync`. Migrator đã thử CREATE/ALTER trong giao dịch rollback. Role Application có CONNECT/USAGE và chưa có CRUD trên bảng thật vì Migration Job chưa tạo `public.song` và `public.alembic_version`. Trước rollout, chạy `rds-post-migration-grants.sql` bằng Migrator sau Job, rồi dùng Application kiểm tra schema. Script chỉ cấp CRUD trên `public.song`, USAGE cho sequence của ID và SELECT trên ledger Alembic. Secret runtime và CA ConfigMap đã chuẩn bị trong namespace. Xem `TV1_RUNTIME_HANDOFF_FOR_TV2.md`.
