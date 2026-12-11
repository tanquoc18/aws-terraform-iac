# KẾ HOẠCH DỰ TOÁN NGÂN SÁCH VÀ QUẢN LÝ CHI PHÍ LAB (PHASE 2)

> **Dự án:** Tự động hóa triển khai ứng dụng 2-Tier theo DevSecOps/GitOps trên AWS  
> **Thực hiện:** Thành viên 1 (Cloud Infrastructure & Platform Engineer)  
> **Khu vực áp dụng:** `us-east-1` (US East - N. Virginia)  
> **Đơn vị tiền tệ:** USD ($)  
> **Ngày cập nhật** 06/12/2026 · **Trạng thái** Projected cost, AWS runtime `NOT VERIFIED`

---

## 1. Bảng Chi Tiết Dự Toán Chi Phí Hạ Tầng AWS (On-Demand)

| Tài nguyên | Thông số kỹ thuật | Số lượng | Đơn giá dự toán (`us-east-1`) | Chi phí theo giờ ($/h) | Chi phí cho 20 giờ Lab ($) |
|---|---|---|---|---|---|
| **EC2 Harbor** | `t3.medium` (2 vCPU, 4GB RAM) | 1 | $0.0416 / giờ | $0.0416 | $0.832 |
| **EC2 K3s Server** | `t3.medium` (2 vCPU, 4GB RAM) | 1 | $0.0416 / giờ | $0.0416 | $0.832 |
| **EC2 K3s Worker** | `t3.large` (2 vCPU, 8GB RAM) | 1 | $0.0832 / giờ | $0.0832 | $1.664 |
| **RDS PostgreSQL** | `db.t3.micro` (Single-AZ, 1 vCPU, 1GB RAM) | 1 | $0.0180 / giờ | $0.0180 | $0.360 |
| **Public IPv4 (Harbor EIP)** | Elastic IP gắn vào EC2 Harbor | 1 | $0.0050 / giờ | $0.0050 | $0.100 |
| **Public IPv4 (Server EIP)** | Elastic IP gắn vào K3s Server | 1 | $0.0050 / giờ | $0.0050 | $0.100 |
| **Public IPv4 (Worker IP)** | Public IP tự động gắn cho K3s Worker | 1 | $0.0050 / giờ | $0.0050 | $0.100 |
| **EBS gp3 Storage (EC2)** | **130 GB gp3** (Chi tiết bên dưới) | 130 GB | $0.0800 / GB-tháng | ~$0.0144 / giờ | ~$0.289 (20h) / $3.47 (10 ngày) |
| **RDS gp3 Storage** | 20 GB gp3 cho PostgreSQL | 20 GB | $0.1150 / GB-tháng | ~$0.0032 / giờ | ~$0.064 (20h) / $0.77 (10 ngày) |
| **S3 State Storage** | S3 Bucket bootstrap (< 100 MB) | 1 | $0.0230 / GB-tháng | Không đáng kể | < $0.010 |

---

## 2. Chi Tiết Phân Bổ 130 GB EBS gp3

Tổng dung lượng ổ cứng EBS trong toàn bộ hệ thống là **130 GB gp3**, phân bổ như sau:
* **EC2 Harbor Root Volume:** 20 GB gp3 (Hệ điều hành Ubuntu 22.04 LTS).
* **EC2 Harbor Dedicated Data Volume:** **60 GB gp3** (Gắn tại `/dev/xvdf`, mount `/data` cho container registry và Trivy DB).
* **EC2 K3s Server Root Volume:** 20 GB gp3 (Hệ điều hành + SQLite database K3s).
* **EC2 K3s Worker Root Volume:** 30 GB gp3 (Hệ điều hành + Docker/containerd images + FastAPI Pods).
* **TỔNG CỘNG: 20 + 60 + 20 + 30 = 130 GB gp3.**

*Chi phí lưu trữ 130 GB EBS:*
* Tính theo tháng (30 ngày): $130 \times 0.08 = \mathbf{\$10.40 / \text{tháng}}$.
* Tính theo ngày: $\$10.40 / 30 = \mathbf{\$0.347 / \text{ngày}}$.

---

## 3. Tổng Hợp Ngân Sách Dự Kiến

* **Chi phí vận hành hệ thống khi ĐANG CHẠY (Running - theo giờ):**
  $$\text{Compute } (\$0.1844) + \text{IPv4 (3 IPs) } (\$0.0150) \approx \mathbf{\$0.1994 / \text{giờ}}$$
  *(Chi phí lưu trữ ổ cứng tính theo ngày/tháng liên tục, không cộng dồn hai lần vào giờ chạy).*

**Giả định 10 ngày (240 giờ).** Cả ba EC2 chạy 20 giờ và dừng 220 giờ. RDS chạy cùng 20 giờ Lab. Hai EIP và EBS/RDS storage giữ suốt kỳ, còn IPv4 tự cấp của Worker chỉ tính trong 20 giờ chạy. Dùng các đơn giá của bảng trên, quy đổi storage theo tháng 30 ngày, dành $0.01 cho S3 và dự phòng $1.00–$1.50 cho transfer/snapshot. Làm tròn sau khi cộng.

| Khoản chi | Cách tính | Dự toán USD |
| --- | --- | --- |
| EC2 compute | 20 × $0.1664 | $3.328 |
| RDS compute đã lên lịch | 20 × $0.0180 | $0.360 |
| Public IPv4 | 20 × 3 × $0.0050 + 220 × 2 × $0.0050 | $2.50 |
| EBS và RDS storage, dự phòng S3 | ($10.40 + $2.30) × 10/30 + $0.01 | ~$4.243 |
| Dự phòng transfer/snapshot | Theo mô hình Lab | $1.00–$1.50 |

| Kịch bản dừng RDS | Giờ compute RDS | Tổng dự toán 10 ngày |
| --- | --- | --- |
| **220 giờ chia thành nhiều khoảng**, mỗi khoảng dưới 168 giờ. Ví dụ 10 phiên ngày chạy 2 giờ rồi dừng 22 giờ. | 20 giờ theo lịch | **$11.43–$11.93** |
| **Yêu cầu dừng một khoảng 220 giờ liên tục**, RDS tự bật ở mốc 168 giờ và chạy đến hết kỳ. EC2 vẫn dừng. | 20 + (220 − 168) = 72 giờ. Phát sinh 52 × $0.018 = **$0.936**. | **$12.37–$12.87** |

Dự phòng theo khoảng cao hơn khi nghỉ Lab dài ngày. Theo hạn mức giả định $100, mức cao nhất là khoảng 12.87% trước các khoản ngoài mô hình. Đối chiếu số dư và chi phí thực tế của Lab theo [runbook](runbook.md). Các con số trên là projected cost. [Giới hạn dừng RDS của AWS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_StopInstance.html)

---

## 4. Chính Sách Chi Phí Khi Hệ Thống Ở Trạng Thái DỪNG (STOPPED)

> [!WARNING]
> **Hiểu đúng về việc tính phí khi Stop Instance:** Dừng máy ảo (Stop) giúp ngắt phí tính toán (Compute), nhưng **KHÔNG NGỪNG TẤT CẢ CÁC KHOẢN PHÍ KHÁC**.

1. **Chi phí Compute (vCPU & RAM):**
   - EC2 instances và RDS instance: Giảm về **$0.00 / giờ** khi ở trạng thái `stopped`.
2. **Chi phí Lưu trữ Ổ cứng (EBS & RDS Storage):**
   - **VẪN TIẾP TỤC BỊ TÍNH PHÍ** vì dữ liệu vẫn được lưu trên ổ đĩa AWS ($10.40/tháng cho 130GB EBS và $2.30/tháng cho 20GB RDS, tương đương ~$0.424/ngày).
3. **Chi phí Địa chỉ Public IPv4 / Elastic IP khi Stop:**
   - **Public IP của Worker:** Tự động giải phóng khi Stop instance $\rightarrow$ **Không tốn phí** khi stop.
   - **2 Elastic IPs (Harbor & K3s Server):** Kể từ 01/02/2024, AWS tính phí **$0.005 / IP / giờ** cho tất cả Public IPv4 in-use. Khi máy chủ dừng, EIP vẫn gắn với ENI của instance $\rightarrow$ **AWS vẫn tiếp tục tính phí $0.005 / IP / giờ** ($0.24 / ngày cho 2 EIPs, tức ~$2.20 cho 220 giờ dừng).
4. **Quy tắc tự động bật của RDS:**
   - Theo cơ chế mặc định của AWS, một RDS instance bị Stop sẽ **tự động khởi động lại sau 7 ngày liên tục** để áp dụng cập nhật bảo trì. Quản trị viên cần chú ý kiểm tra trước mốc 7 ngày.

---

## 5. Chiến Lược Tiết Kiệm Chi Phí & Kế Hoạch Teardown

1. **Sau mỗi buổi học:** Ghi giờ RDS thực sự chuyển sang `stopped`, trạng thái EC2 và hai EIP còn giữ.
2. **Khi nghỉ dài:** Kiểm tra lại trước ngày thứ bảy và xác minh sau mốc tự khởi động. Nếu chưa có phiên Lab hoặc quyền vận hành, dùng kịch bản 220 giờ liên tục để dự phòng ngân sách. Chi phí nền cho EBS/RDS và hai EIP còn giữ xấp xỉ $0.66/ngày, trước chi phí backup/S3 và RDS compute sau khi tự bật.
3. **Kết thúc Phase 2:** Đối chiếu cost log, snapshot cần giữ và các tài nguyên tính phí. Teardown chỉ thực hiện theo [runbook](runbook.md) đã được phê duyệt.
