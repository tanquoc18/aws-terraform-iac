# BÁO CÁO TỔNG KẾT PHASE 2 — THÀNH VIÊN 1 (CLOUD INFRASTRUCTURE & PLATFORM)

> **Dự án:** Tự động hóa triển khai ứng dụng 2-Tier theo DevSecOps/GitOps trên AWS  
> **Người thực hiện:** Thành viên 1 — Nguyễn Tấn Quốc (Cloud Infrastructure & Platform Engineer)  
> **Repository quản lý:** `aws-terraform-iac`  
> **Ngày lập:** 22/11/2026 (Cập nhật RDS và K3s ngày 06/12/2026)\
> **Tài liệu tham chiếu:** `PHASE2.md` v1.0  
> **Trạng thái hiện tại:** **`PARTIAL`** (Đã xử lý checklist V6 của TV1 và xác minh offline. Chờ review trước V7 và kiểm chứng AWS runtime.)

---

## 1. Tóm Tắt Khối Lượng Công Việc Đã Thực Hiện Của Thành Viên 1

Trong Phase 2, Thành viên 1 phụ trách toàn bộ hạ tầng và nền tảng của repo `aws-terraform-iac`:

### 1.1. Kiến Trúc Mạng & An Ninh Hạ Tầng (Terraform)
* **S3 Remote State & Native State Locking:** Module `bootstrap/` cấu hình S3 bucket `devops-lab-tfstate-us-east-1` có Versioning, mã hóa SSE-S3 (`AES256`), public access block; backend sử dụng S3 Native Locking (`use_lockfile = true`, Terraform >= 1.11).
* **VPC Hai Tầng (2-Tier Network):** CIDR `10.0.0.0/16` phân tách trên 2 AZs thực tế (`us-east-1a` và `us-east-1b`): 2 Public Subnets và 2 Private DB Subnets. Tiết kiệm chi phí bằng cách không dùng NAT Gateway.
* **Security Group Chaining Nghiêm Ngặt:** 
  - Toàn bộ descriptions chuẩn ASCII.
  - Thêm validation chặt chẽ cho `my_ip_cidr` (chỉ chấp nhận prefix `/32`) và `project_name` (chặn tiền tố `sg-`).
  - Áp dụng `referenced_security_group_id` cho 4 Security Groups:
    + `sg-k3s-worker`: Chặn 100% Inbound Internet, gỡ bỏ toàn bộ dải NodePort mặc định.
    + `sg-rds`: Chỉ mở duy nhất port 5432 từ `sg-k3s-worker`. Server và Harbor bị DROP.
    + `sg-k3s-server` & `sg-harbor`: Port quản trị SSH (22) và K8s API (6443) chỉ mở cho `my_ip_cidr`.
* **Cấu hình tài nguyên EC2 & RDS:**
  - **Harbor:** `t3.medium`, 20GB root gp3, ổ đĩa lưu trữ riêng biệt **EBS 60GB gp3**, gắn Elastic IP tĩnh.
  - **K3s Server:** `t3.medium`, 20GB root gp3, gắn Elastic IP tĩnh.
  - **K3s Worker:** `t3.large`, 30GB root gp3, Public IP egress tải image.
  - **RDS PostgreSQL 16:** `db.t3.micro`, 20GB gp3 mã hóa at rest với `storage_encrypted = true`, `publicly_accessible = false`, DB subnet group 2 AZ và bắt buộc TLS với `rds.force_ssl = 1`. Database production và mặc định cho lần tạo mới là `songs_db`.
  - **EC2:** Mã hóa cả ba root EBS và EBS dữ liệu Harbor. Bật IMDS và chỉ cho phép IMDSv2. Các dịch vụ dùng khóa KMS mặc định của Lab.
  - Ba EC2 khai báo `LabInstanceProfile`. SSM Session Manager vẫn `NOT VERIFIED` theo ADR-07.
  - Xóa 100% mock IP/endpoint; bảo vệ `db_password` và các endpoints bằng `sensitive = true`.

### 1.2. Nền Tảng Tự Động Hóa OS & Cụm Kubernetes (Ansible)
* **Dynamic Inventory:** Script `ansible/inventory/generate_inventory.py` sinh file `hosts.ini` từ live Terraform outputs.
* **SSH ProxyJump Bảo Mật:** Kết nối vào Worker node nhảy cầu qua K3s Server Bastion, **bật xác thực host key an toàn** (`StrictHostKeyChecking=accept-new`), không tắt host key checking.
* **Sáu role Ansible:**
  - `common`: Tắt swap vĩnh viễn, nạp kernel modules `overlay`, `br_netfilter` và sysctl cho CNI Flannel.
  - `docker`: Docker CE Engine + Compose plugin, log driver giới hạn 50MB chống tràn ổ cứng.
  - `harbor`: Nhận diện đĩa an toàn bằng Volume ID do Terraform xuất (`identify-nvme-ebs-device`), kiểm tra dung lượng ~60GB và loại trừ root disk trước khi format và mount theo UUID ext4 vào `/data`, sinh cert TLS SAN (`hub.<EIP>.nip.io`), cài đặt Harbor v2.15.5 kèm Trivy Scanner, phân phối Root CA, tách biệt mật khẩu admin và mật khẩu database (`harbor_admin_password`, `harbor_db_password`), không hardcode mật khẩu trong source code.
  - `k3s-server` & `k3s-agent`: Ghim K3s **`v1.35.10+k3s1`**, đặt tên node `k3s-server` và `k3s-worker`, cấu hình ServiceLB chọn Server qua `enablelb=true` và đặt nhãn `devops-2tier.local/role=worker` cho workload. Cả hai node sử dụng Harbor Root CA trong `registries.yaml`. Kubeconfig và token được bảo vệ trong log Ansible.
  - `monitoring-agent`: Cài đặt hoặc nâng cấp Node Exporter `1.13.1` sau khi đối chiếu SHA-256 của Linux amd64 release asset. Service tiếp tục lắng nghe cổng 9100.
* **Dependencies Collections:** Bổ sung `ansible/requirements.yml` ghim collections `ansible.posix` và `community.general`.

---

## 2. Danh Mục Hồ Sơ Bàn Giao (Deliverables)

```text
aws-terraform-iac/
├── bootstrap/                    # Module S3 Remote State + Versioning + SSE
├── terraform/                    # Root module điều phối hạ tầng chính
│   ├── backend.tf                # S3 Native Locking (use_lockfile = true)
│   ├── versions.tf               # Provider constraint >= 5.30
│   ├── modules/
│   │   ├── vpc/                  # VPC 10.0.0.0/16, 2 Public + 2 Private DB Subnets
│   │   ├── security/             # Security Group Chaining (ASCII descriptions, strict validation)
│   │   ├── ec2-harbor/           # Harbor EC2 + 60GB EBS + EIP
│   │   ├── ec2-k3s/              # K3s Server (t3.medium) + Worker (t3.large)
│   │   └── rds/                  # RDS PostgreSQL 16.16 (db.t3.micro, force_ssl=1, private)
├── ansible/
│   ├── requirements.yml          # Collections: ansible.posix, community.general
│   ├── inventory/
│   │   └── generate_inventory.py # Trình sinh inventory động từ live Terraform
│   ├── playbooks/01-site.yml     # Playbook điều phối toàn diện
│   └── roles/{common,docker,harbor,k3s-server,k3s-agent,monitoring-agent}/
├── docs/phase2/
│   ├── 00-baseline.md            # Chốt baseline Git & đối chiếu 53/63 backend tests
│   ├── 01-preflight.md           # Xác minh 6 thông số trên AWS Academy (đã ẩn email)
│   ├── adr.md                    # 12 ADRs cập nhật theo review phản biện (PENDING_REVIEW)
│   ├── cost-budget.md            # Dự toán ngân sách chuẩn: 130GB EBS, 3 IPv4, phí khi stopped
│   ├── 02-state-validation.md    # Báo cáo S3 Remote State & Lockfile
│   ├── 03-network.md             # Sơ đồ mạng VPC & Security Group matrix
│   ├── 04-resources.md           # Báo cáo chi tiết EC2, EBS 60GB, RDS
│   ├── 05-plan-and-apply.md      # Biên bản review Plan & Apply (Gate 1)
│   ├── 06-ansible.md             # Báo cáo Ansible & SSH ProxyJump
│   ├── 07-harbor.md             # Báo cáo Harbor HTTPS Registry
│   ├── 08-k3s.md                # Báo cáo cụm K3s (2 nodes Ready, ServiceLB placement)
│   ├── 10-acceptance.md         # Khung nghiệm thu E2E Checklist A01-A15 (phân định rõ trạng thái)
│   └── runbook.md               # Quy trình start/stop tiết kiệm chi phí & backup
├── REPORT_PHASE2_TV1.md          # Báo cáo tổng kết Thành viên 1
```

---

## 3. Kế Hoạch Tiếp Theo Để Hoàn Thành Gate 1 và Gate 2

1. **Gate 1:** Trình Thành viên 2 bản `terraform plan` để hai bên cùng đối chiếu, xác nhận chi phí và cấp phép chạy `terraform apply`.
2. **Platform Deployment:** Chạy Ansible playbooks trên hạ tầng AWS thực tế để thiết lập Harbor HTTPS và K3s Cluster.
3. **App Deployment & Gate 2:** Thành viên 2 triển khai Migration Job và FastAPI lên Worker, cùng đối chiếu thực tế các tiêu chí A01–A15 để chuyển trạng thái sang `PASS` với log runtime đầy đủ.

## 4. Review V5

### Files changed

| Worktree | Files | Thay đổi |
|---|---|---|
| TV1 Implementation (`648676f` + bản sửa local) | `ansible/roles/{common,docker,harbor,k3s-server,k3s-agent,monitoring-agent}/tasks/main.yml` | Guard check mode cho các tác vụ runtime, tên và label K3s, Node Exporter có xác minh SHA-256 |
| TV1 Implementation | `terraform/modules/{ec2-harbor,ec2-k3s,rds}/main.tf` | IMDSv2 và mã hóa lưu trữ |
| TV1 Implementation | `docs/phase2/{04-resources,05-plan-and-apply,06-ansible,08-k3s,10-acceptance,adr}.md`, `REPORT_PHASE2_TV1.md` | Đồng bộ cấu hình và cập nhật bằng chứng, trạng thái Gate 1/Gate 2 |
| TV1 Gate 0 (`2d7b0e6` + bản sửa local) | `docs/phase2/adr.md` | Đồng bộ ADR-07 giữa hai nhánh |
| TV2 Phase 2 (worktree detached từ `4f8ac10`) | `deploy/phase2/{README.md,render.py,tests/test_render.py}` | Renderer mặc định tạo cùng `nodeSelector` cho Job và Deployment. Giữ tùy chọn truyền label đã xác nhận. |
| Workspace | `HANDOVER_FOR_CODEX.md` | Cập nhật tên và label Worker trong thông tin bàn giao |

### Các mục V5 đã sửa

- Worker đăng ký với `devops-2tier.local/role=worker`. NodeRestriction giữ nguyên. Manifest mẫu của TV1, Migration Job và Deployment do TV2 render đều dùng selector này.
- `--check --diff` bỏ qua apt và các thao tác kernel/sysctl phụ thuộc runtime, Docker, mount EBS và toàn bộ provisioning Harbor, phân phối CA và cấu hình registry phụ thuộc CA, cài K3s, chờ/đọc token, xuất kubeconfig và cài Node Exporter. Kiểm tra swap chỉ đọc. Các tác vụ cấu hình tĩnh vẫn được mô phỏng.
- Node Exporter `1.13.1` được xác minh trước khi giải nén. Role phát hiện bản cũ để nâng cấp binary và restart service khi binary đổi. Systemd unit và SG 9100 giữ nguyên. [Release asset Linux amd64](https://github.com/prometheus/node_exporter/releases/expanded_assets/v1.13.1)
- Ba EC2 yêu cầu IMDSv2. Ba root EBS, EBS dữ liệu Harbor và RDS storage có mã hóa at rest. Cấu hình dùng khóa mặc định và không tạo KMS key.
- ADR-07 ghi SSM `NOT VERIFIED`. Bảng Gate 1 để trống kết quả đến khi có Plan. A15 ghi dự toán chi phí (projected cost). Danh sách gói trong P2-06 khớp common role.

### Kiểm thử thực tế ngày 05/12/2026

| Lệnh hoặc kiểm tra | Kết quả thực tế |
|---|---|
| `python -B -m unittest discover -s aws-terraform-iac/ansible/inventory -v` | `Ran 3 tests`, `OK` |
| `python -B -m pytest deploy/phase2/tests/test_render.py -p no:cacheprovider -q` tại worktree TV2 | `40 passed in 5.11s` với Pytest 8.4.2 |
| PyYAML và đối chiếu nguồn | Parse 8 file Ansible và 5 object Kubernetes render từ 3 file. Job, Deployment và Pod mẫu có cùng selector. Các output Terraform khớp inventory generator. Hai tên node, mười package và bốn tài liệu Gate 0 khớp. |
| `bash -n` | Sáu đoạn pass, gồm năm shell task Ansible và một EC2 `user_data` |
| `terraform fmt -check -recursive` và `terraform validate -no-color` | Cả `bootstrap/` và `terraform/` exit 0. Validate trả về `Success! The configuration is valid.` |
| `ansible-playbook -i <inventory-fixture> playbooks/01-site.yml --syntax-check` | Exit 0 trên Ubuntu WSL với `ansible.posix 1.5.4` và `community.general 9.5.1` |
| `ansible-playbook -i <inventory-fixture> playbooks/01-site.yml --check --diff -f 1` | Exit 0 trên ba host alias kết nối local WSL. Cả mười artifact kiểm tra đều vắng mặt trước và sau. Các task CA, installer, health check, token và kubeconfig đều báo `skipping`. |
| Tải Node Exporter và chạy `Get-FileHash -Algorithm SHA256` | Khớp release asset `5c00c5234f1ee45900b25539a5a0ab82146a098c15c16a4ec3bc855b597a6477` |

TV1 chạy lại trên máy local và xác nhận `git diff --check` exit 0, Terraform valid ở cả hai thư mục, 3 test inventory pass, Ansible syntax-check và dry-run pass, 40 test renderer pass trong 3,97 giây. Job và Deployment render cùng selector `devops-2tier.local/role=worker`.

Output recap từ check mode. `changed` là số thay đổi Ansible dự kiến trong mô phỏng.

```text
harbor_fixture : ok=5  changed=1  unreachable=0  failed=0  skipped=51
server_fixture : ok=7  changed=3  unreachable=0  failed=0  skipped=20
worker_fixture : ok=7  changed=3  unreachable=0  failed=0  skipped=15
```

### Chưa kiểm chứng và blocker còn lại

- **Gate 1:** Chưa có Plan với quyền Lab và backend thật. Cần đối chiếu các hành động thay thế nếu hạ tầng đang tồn tại và xác nhận IAM, SSM, khóa mặc định và ngân sách trong phiên Lab được duyệt.
- **Gate 2:** Chưa kiểm chứng cài/nâng cấp Node Exporter, hội tụ Ansible, Harbor TLS và push/pull, mount sau reboot, K3s node registration/scheduling, RDS migration, workload hoặc chi phí thực tế. Nếu cụm đã cài từ cấu hình cũ, cần đối chiếu tên và label thực tế trước khi render workload.
- **Phối hợp TV2:** Bản sửa renderer ở worktree local TV2. Cần TV2 review và tiếp nhận trước khi dùng làm bản phát hành workload.
- Kiểm thử V5 chạy local. Chưa thực hiện apply, destroy, thay đổi tài nguyên AWS, triển khai Harbor/K3s hoặc migration RDS.

## 5. Hoàn tất chỉnh sửa TV1 V6 và chuẩn bị review V7

**Ngày kiểm tra** 06/12/2026 · **Nhánh** `feature/phase2-iac-implementation` · **Git HEAD** `9cae443d065859e31dc750144211063536911954`. Các thay đổi dưới đây ở working tree local.

### Files changed

| Files | Nội dung |
| --- | --- |
| `terraform/variables.tf`, `terraform/modules/rds/variables.tf`, `terraform/terraform.tfvars.example` | Mặc định `songs_db` áp dụng cho RDS tạo mới |
| `terraform/outputs.tf`, `terraform/modules/rds/outputs.tf` | Root export `rds_db_name` từ database khởi tạo do RDS báo |
| `ansible/roles/{k3s-server,k3s-agent}/tasks/main.yml` và `templates/config.yaml.j2` của hai role | YAML quản lý IP, TLS, tên node và label. Bảo trì node hiện hữu cần opt-in. Node mất unit mà còn dữ liệu dừng để phục hồi. Worker dùng join token file `0600`. |
| `ansible/inventory/hosts.ini.tpl` | Đồng bộ inventory template với generator, gồm Worker private IP, ProxyJump qua Server và xác thực host key |
| `docs/phase2/{04-resources,05-plan-and-apply,06-ansible,08-k3s,09-rds-connection-handover,10-acceptance}.md` | Đồng bộ contract, output, cấu hình K3s và điều kiện xác minh |
| `docs/phase2/cost-budget.md`, `docs/phase2/runbook.md` | Tính kịch bản RDS tự bật sau 168 giờ, theo dõi chi phí và hướng dẫn bảo trì/migration |
| `docs/phase2/07-harbor.md`, `REPORT_PHASE2_TV1.md` | Bằng chứng artifact Harbor, kiểm thử offline, trạng thái các Gate |
| `../HANDOVER_FOR_CODEX.md`, `../kịch bản/Plan_DevOps.md` | Đồng bộ database production trong tài liệu workspace |

### Kết quả kiểm thử

| Kiểm tra | Kết quả thực tế |
| --- | --- |
| `terraform fmt -check -recursive`, `terraform init -backend=false -input=false -lockfile=readonly`, `terraform validate` | Mỗi lệnh exit `0` ở cả `bootstrap/` và `terraform/`. Provider `6.73.0` được tái sử dụng từ lockfile. |
| `ansible-galaxy collection install -r requirements.yml` | Exit `0` khi cài vào thư mục tạm WSL. `ansible.posix 1.5.4`, `community.general 9.5.1`. |
| `ansible-playbook --syntax-check` | Exit `0` với fixture sinh từ inventory generator và Terraform outputs giả lập |
| Python inventory unit tests, PyYAML và Bash syntax | 3/3 test pass trong 0,025 giây. Parse 8 file YAML Ansible và `bash -n` pass 6 đoạn. Đối chiếu `songs_db`, output, PostgreSQL 16.9, TLS và SG TCP 5432 pass. |
| Orchestration và bảo trì K3s | Fixture khớp template, targeting đúng thứ tự common → Harbor → Server → Worker. Worker dùng IP private và ProxyJump, token đọc từ đúng Server. Kiểm thử biểu thức cho node mới, node hiện hữu có/không opt-in, dry-run, trạng thái thiếu unit còn dữ liệu và điều kiện restart pass. |
| Render K3s và selector TV2 | Trong lượt kiểm tra cùng ngày đã render cả hai template K3s và parse 5 đối tượng Kubernetes. IP, TLS SAN, ServiceLB, Worker label, token path và TLS contract TV2 khớp. |
| `ansible-playbook --check --diff -f 1` | Exit `0` trên ba alias kết nối local WSL, tất cả `failed=0 unreachable=0`. Harbor skip 51 task, Server skip 21, Worker skip 21. Runtime artifact được kiểm tra vẫn vắng mặt. |
| Harbor artifact và Sigstore | SHA-256 của installer và bundle khớp release. Cosign `v3.1.6` xác minh issuer và workflow/tag chính thức, `Verified OK`, exit `0`. [Bằng chứng Harbor](docs/phase2/07-harbor.md) |
| Dự toán RDS | Kiểm tra số học bằng Decimal. 220 giờ dừng rải rác **$11.43–$11.93**. Dừng liền 220 giờ và RDS chạy thêm 52 giờ **$12.37–$12.87**, tăng $0.936 trước làm tròn. [Dự toán](docs/phase2/cost-budget.md) |

### Trạng thái các Gate

| Gate | Trạng thái | Bằng chứng hoặc phần còn thiếu |
| --- | --- | --- |
| Gate 0 | `PARTIAL / PENDING_REVIEW` | Preflight lịch sử chỉ xác minh một phần. PR #3 vẫn mở tại `7da0da9`. Dự toán cập nhật nằm trên worktree Implementation và cần đối chiếu khi hợp nhất hai nhánh. [Preflight](docs/phase2/01-preflight.md) · [PR #3](https://github.com/tanquoc18/aws-terraform-iac/pull/3) |
| Gate 1 | `PENDING_APPROVAL / BLOCKED` | PR #2 vẫn mở tại `9cae443`. STS trả `ExpiredToken` (exit `254`), nên chưa xác minh RDS hiện hữu và chưa có Plan Gate 1. [Gate 1](docs/phase2/05-plan-and-apply.md) · [PR #2](https://github.com/tanquoc18/aws-terraform-iac/pull/2) |
| Gate 2 | `NOT VERIFIED` | Chưa có bằng chứng AWS deployment, K3s workload, Harbor push/pull, RDS migration, kết nối thực hoặc chi phí A15. [Checklist nghiệm thu](docs/phase2/10-acceptance.md) |

### Tác động dữ liệu và blockers

- **Contract production.** Backend và Migration Job cùng dùng `songs_db`. Gate 1A đã xác nhận offering và cập nhật pin PostgreSQL lên `16.16`. RDS vẫn dùng mạng private, `rds.force_ssl = 1` và TCP 5432 chỉ từ Worker SG. Endpoint, CA và hai role database chờ xác minh runtime.
- **RDS hiện hữu.** Đổi `db_name` trên instance được quản lý khiến provider `6.73.0` đề xuất thay thế. Thiết lập Lab `skip_final_snapshot = true` có thể dẫn đến mất dữ liệu nếu thực hiện thay thế. Ở Gate 1, xác minh instance trước, đối chiếu Plan và dừng nếu có thay thế do chênh lệch tên DB. [Đánh giá bàn giao RDS](docs/phase2/09-rds-connection-handover.md)
- **K3s runtime — NOT VERIFIED.** Chưa kiểm chứng rollout, restart và hội tụ trên cụm thật. Bảo trì node hiện hữu cần opt-in đúng host. Đổi danh tính node, vị trí dữ liệu hoặc tiếp nhận unit tùy biến cần kế hoạch migration riêng. [Runbook](docs/phase2/runbook.md)
- Phiên này chỉ cập nhật local. Chưa chạy AWS apply/destroy, Ansible deployment, migration, commit, push hoặc merge.
