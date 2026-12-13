# P2-07 — BÁO CÁO TRIỂN KHAI HARBOR HTTPS REGISTRY TRÊN EBS 60GB

> **Dự án:** Tự động hóa triển khai ứng dụng 2-Tier theo DevSecOps/GitOps trên AWS  
> **Thực hiện:** Thành viên 1 (Cloud Infrastructure & Platform Engineer)  
> **Ngày lập:** 22/11/2026 (Cập nhật đối chiếu review: 23/11/2026)  
> **Tài liệu tham chiếu:** `PHASE2.md` v1.0, Work Package P2-07  
> **Trạng thái:** `PASS_RUNTIME` ngày 12/12/2026. DNS, HTTPS, private CA, Harbor health và EBS được kiểm chứng. Registry smoke PASS.

---

## 1. Kiến Trúc Lưu Trữ & Tên Miền Harbor

- **Máy chủ:** EC2 `t3.medium` tại Public Subnet 2.
- **Lưu trữ chuyên dụng:** Gắn ổ cứng EBS **60GB gp3** định dạng `ext4` và mount vào thư mục `/data`. Script Ansible tự động nhận diện chính xác thiết bị theo EBS Volume ID (`vol-xxxx`) do Terraform xuất ra (tuân thủ tài liệu AWS `identify-nvme-ebs-device`), kiểm tra kích thước ~60GB và xác nhận không phải ổ root trước khi format/mount; loại bỏ hoàn toàn các fallback không xác minh danh tính volume, bảo đảm fail-closed an toàn tuyệt đối.
- **Domain Wildcard:** `hub.<HARBOR_EIP>.nip.io` phân giải trực tiếp về Elastic IP của Harbor.
- **Private VPC Route:** K3s Server và Worker tự động ánh xạ `hub.<HARBOR_EIP>.nip.io` về Private IP nội bộ của Harbor (`10.0.2.x`) trong `/etc/hosts` để kéo image siêu tốc qua mạng nội bộ.

---

## 2. Chiến Lược Chứng Chỉ TLS & Root CA Trust

Role cài mới Harbor `v2.15.5` bằng online installer và đối chiếu SHA-256 từ [Harbor Release Assets](https://github.com/goharbor/harbor/releases/expanded_assets/v2.15.5) trước khi giải nén. Với máy đã chạy Harbor phiên bản khác, thực hiện quy trình nâng cấp Harbor riêng.

### Bằng chứng xác minh bộ cài v2.15.5

Ngày 06/12/2026, tải online installer và Sigstore bundle từ cùng release chính thức. Cả hai SHA-256 đo trên file tải về đều khớp metadata release. [Harbor release assets](https://github.com/goharbor/harbor/releases/expanded_assets/v2.15.5)

| Asset | SHA-256 thực tế | Kết quả |
| --- | --- | --- |
| `harbor-online-installer-v2.15.5.tgz` | `6b3aa89c868d975549be7dad7238bf1f674fc248711a0913b42d65832f589b7d` | PASS |
| `harbor-online-installer-v2.15.5.tgz.sigstore.json` | `f328f36baaf7ad47d8ba09ff01cb5de0e3c7bfff6c4d1c264bc538d670085405` | PASS |

Cosign `v3.1.6` đã được đối chiếu SHA-256 từ release chính thức trước khi dùng. Xác minh bundle với issuer GitHub Actions và identity chính xác của workflow/tag trả `Verified OK`, exit `0`. [Cosign release](https://github.com/sigstore/cosign/releases/expanded_assets/v3.1.6) · [Hướng dẫn Harbor](https://github.com/goharbor/harbor/blob/v2.15.5/docs/signature-verification.md)

```bash
cosign verify-blob \
  --bundle harbor-online-installer-v2.15.5.tgz.sigstore.json \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/goharbor/harbor/.github/workflows/publish_release.yml@refs/tags/v2.15.5 \
  harbor-online-installer-v2.15.5.tgz
```

Kết quả Sigstore áp dụng cho artifact đã tải để review. Role Ansible kiểm tra SHA-256 khi tải. Triển khai Harbor và nghiệm thu runtime vẫn `NOT VERIFIED`.

> [!IMPORTANT]
> **Tuân thủ DevSecOps:** Tuyệt đối không sử dụng cờ `--insecure-registry` hoặc cờ `-k / --insecure` để bỏ qua kiểm tra chứng chỉ. Mọi giao tiếp registry bắt buộc phải xác thực TLS hợp lệ qua Root CA.

1. **Sinh Private Root CA:**
   - Tạo CA nội bộ tại `/data/cert/ca.key` và `/data/cert/ca.crt` (Thời hạn 365 ngày).
2. **Khai báo Subject Alternative Names (SAN) hợp lệ:**
   - `DNS.1 = hub.<HARBOR_EIP>.nip.io`
   - `DNS.2 = localhost`
   - `IP.1 = <HARBOR_PRIVATE_IP>`
   - `IP.2 = <HARBOR_EIP>`
   - `IP.3 = 127.0.0.1`
3. **Phân phối Root CA:**
   - Root CA (`ca.crt`) được Ansible tự động fetch về máy điều khiển và phân phối vào:
     + Hệ thống CA trust của máy chủ Harbor (`/usr/local/share/ca-certificates/harbor-ca.crt`).
     + `/etc/rancher/k3s/registries.yaml` trên cả K3s Server và Worker node.
4. **Bảo mật Credentials:**
   - Mật khẩu admin và mật khẩu database được quản lý tách biệt qua biến môi trường hoặc Ansible Vault (`harbor_admin_password`, `harbor_db_password`), nghiêm cấm dùng chung hoặc hardcode trong Git.
   - File cấu hình `harbor.yml` được đặt phân quyền bảo mật nghiêm ngặt `mode: 0600` với cờ `no_log: true`.

---

## 3. Các Lệnh Kiểm Chứng Harbor Registry

Sau khi reboot EC2 Harbor ở Gate 2, chạy `findmnt --mountpoint /data -o SOURCE,FSTYPE,TARGET` và đối chiếu mục `/data` trong `/etc/fstab` với UUID ext4 của EBS đã xác minh. Sau đó kiểm tra lại HTTPS và push/pull theo các bước dưới đây.

1. **Kiểm tra trạng thái Service & Containers:**
   ```bash
   docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
   # Kỳ vọng: harbor-core, harbor-db, harbor-portal, registry, trivy đều Up (healthy)
   ```
2. **Kiểm tra Health API qua HTTPS với CA Trust (Bật xác thực TLS):**
   ```bash
   curl --cacert /data/cert/ca.crt https://hub.<HARBOR_EIP>.nip.io/api/v2.0/ping
   # Kỳ vọng: HTTP/1.1 200 OK với phản hồi "pong"
   ```
3. **Thử nghiệm Đăng nhập và Push Image bằng Docker CLI (Khớp TV2 Workload):**
   ```bash
   # Sử dụng biến môi trường cho credentials
   echo "$HARBOR_PASSWORD" | docker login hub.<HARBOR_EIP>.nip.io -u <ROBOT_OR_ADMIN_USER> --password-stdin
   docker tag song-management:$SOURCE_SHA hub.<HARBOR_EIP>.nip.io/<project>/song-management:$SOURCE_SHA
   docker push hub.<HARBOR_EIP>.nip.io/<project>/song-management:$SOURCE_SHA
   docker buildx imagetools inspect hub.<HARBOR_EIP>.nip.io/<project>/song-management:$SOURCE_SHA
   ```


## Kiểm chứng runtime Gate 2

Harbor v2.15.5 đã chạy với cấu hình jobservice, notification và log bắt buộc. Harbor prepare parser đã đọc được bản render với mật khẩu giả trước khi chạy lại. TLS SAN, CA, health API, registry bind trên EBS gp3 60 GiB và Node Exporter 1.13.1 đã đối chiếu. CA công khai để bàn giao lưu ngoài Git. Chi tiết trong `GATE2_PLATFORM_DEPLOYMENT_REPORT.md`.

## Bàn giao runtime TV2 (13/12/2026)

Harbor HTTPS đã được khôi phục trong phiên Lab mới bằng thao tác khởi động các container hiện hữu sau phê duyệt. Health dùng private CA đã bàn giao ở Gate 2. Project `lab` có hai robot riêng, quyền pull/push và pull-only. TV1 đã xác minh token thực và tạo `harbor-pull` trong namespace `song-management`. Bản Vault của robot Push lưu trong controller WSL để chuyển qua kênh bảo mật. Xem `TV1_RUNTIME_HANDOFF_FOR_TV2.md`.
