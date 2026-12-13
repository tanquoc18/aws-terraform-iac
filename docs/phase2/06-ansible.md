# P2-06 — BÁO CÁO CẤU HÌNH ANSIBLE VÀ ĐƯỜNG QUẢN TRỊ BASTION / SSM

> **Dự án:** Tự động hóa triển khai ứng dụng 2-Tier theo DevSecOps/GitOps trên AWS  
> **Thực hiện:** Thành viên 1 (Cloud Infrastructure & Platform Engineer)  
> **Ngày lập:** 22/11/2026  
> **Tài liệu tham chiếu:** `PHASE2.md` v1.0, Work Package P2-06  
> **Trạng thái:** Gate 2 `PASS` ngày 12/12/2026. Ansible quản trị cả ba EC2 qua SSH trên AWS Session Manager với host key nghiêm ngặt. Harbor v2.15.5 phục vụ HTTPS với private CA. Hai node K3s v1.35.10+k3s1 Ready. Registry smoke PASS, idempotency PASS, Worker → RDS TCP/5432 đã xác minh. Xem `GATE2_PLATFORM_DEPLOYMENT_REPORT.md`.

---

## 1. Cơ Chế Sinh Inventory Tự Động Từ Terraform Outputs

File script `ansible/inventory/generate_inventory.py` tự động đọc `terraform output -json` từ thư mục `terraform/` và sinh ra `ansible/inventory/hosts.ini` với đầy đủ các thuộc tính thật:

```ini
[harbor]
harbor_server ansible_host=<HARBOR_EIP> harbor_private_ip=10.0.2.x ansible_user=ubuntu

[k3s_server]
k3s_master ansible_host=<SERVER_EIP> server_private_ip=10.0.1.x ansible_user=ubuntu

[k3s_worker]
# Worker CHẶN 100% Inbound Internet. Quản trị nghiêm ngặt qua SSH ProxyJump qua Server Bastion
k3s_node1 ansible_host=10.0.1.y worker_private_ip=10.0.1.y ansible_user=ubuntu ansible_ssh_common_args='-o ProxyJump=ubuntu@<SERVER_EIP>'
```

* **Zero Placeholder IPs:** Không tồn tại bất kỳ IP tĩnh hay giả lập nào.
* **Bảo vệ Worker:** Worker không mở cổng SSH ra Internet, mọi kết nối Ansible đều nhảy cầu (Jump) qua máy chủ K3s Server Bastion.
* **Cấu hình `ansible.cfg`:** Giữ nguyên `host_key_checking = True` (hoặc `StrictHostKeyChecking=accept-new` an toàn) để ngăn chặn tấn công Man-In-The-Middle.
* **Tên node Kubernetes:** `k3s_master` và `k3s_node1` là alias inventory. Role K3s đặt tên node tương ứng là `k3s-server` và `k3s-worker`.

---

## 2. Hoàn Thiện Các Roles Thực Tế (Không Dùng Debug Giả)

1. **Role `common`:**
   - Tắt Swap hoàn toàn (`swapoff -a` có guard kiểm tra và comment fstab).
   - Nạp kernel modules `overlay`, `br_netfilter` cho CNI Flannel.
   - Kích hoạt sysctl `net.ipv4.ip_forward`, `net.bridge.bridge-nf-call-iptables` và `net.bridge.bridge-nf-call-ip6tables` với giá trị `1`.
   - Cài các gói cơ sở `ca-certificates`, `curl`, `gnupg`, `lsb-release`, `apt-transport-https`, `software-properties-common`, `htop`, `jq`, `tar` và `gzip`.
2. **Role `docker`:**
   - Cài đặt Docker CE Engine, containerd.io và Docker Compose plugin chính thức từ kho Docker Ubuntu Jammy.
   - Thiết lập `/etc/docker/daemon.json` với log driver `json-file` giới hạn `max-size: 50m`, `max-file: 3` chống tràn ổ cứng EBS.
   - Kích hoạt service Docker khởi động cùng OS.
3. **Role `k3s-server` và `k3s-agent`:**
   - Render thiết lập node từ template YAML và dùng systemd drop-in để áp dụng nhất quán cho cả lần cài mới và lần cấu hình lại.
   - Khởi động service mới sau khi cấu hình đã sẵn sàng. Với service đang có, cấu hình và restart cần opt-in trên host; restart chỉ xảy ra khi nội dung được quản lý thay đổi. Xem chi tiết ở [P2-08](08-k3s.md).

---

## 3. Quy Trình Kiểm Thử Cú Pháp & Hội Tụ (Idempotency)

```bash
# 1. Kiểm tra cú pháp (Syntax Check)
ansible-playbook -i inventory/hosts.ini playbooks/01-site.yml --syntax-check

# 2. Chạy thử nghiệm mô phỏng (Dry-run)
ansible-playbook -i inventory/hosts.ini playbooks/01-site.yml --check --diff

# 3. Chạy thực tế Lần 1 (Setup toàn diện)
ansible-playbook -i inventory/hosts.ini playbooks/01-site.yml

# 4. Chạy kiểm chứng Hội tụ Lần 2 (Idempotency Proof)
ansible-playbook -i inventory/hosts.ini playbooks/01-site.yml
# Kỳ vọng: Toàn bộ tasks đều trả về 'ok', changed=0, failed=0
```

> [!NOTE]
> **Giới hạn và phạm vi kiểm tra `--check` (dry-run):**
> `--check --diff` mô phỏng các thay đổi tĩnh như fstab, cấu hình module kernel, thư mục cấu hình K3s và mục DNS nội bộ trong `/etc/hosts`. Các bước apt, nạp module và sysctl, Docker, EBS/Harbor, CA, installer, health check, token/kubeconfig K3s và Node Exporter chạy ở chế độ thực thi. Dry-run bỏ qua các bước này để hoạt động trên máy mới chưa có dịch vụ hoặc artifact. Kiểm chứng kết nối, hội tụ và kết quả runtime cần chạy riêng trên hạ tầng đã được duyệt.


## Kiểm chứng runtime Gate 2 (12/12/2026)

WSL dùng AWS CLI và Session Manager plugin đã xác minh chữ ký. Controller dùng inventory thật, key vockey, known_hosts đã đối chiếu EC2 Console và `AWS-StartSSHSession`. Ansible ping và become đạt trên ba node. Transport SSM dùng cho cả Harbor, Server và Worker theo ADR-07. Đường SSH Worker nội bộ chỉ nhận qua Server theo thiết kế. Lần chạy lại playbook PASS.
