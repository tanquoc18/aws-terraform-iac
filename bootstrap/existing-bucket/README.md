# Phục hồi S3 bootstrap trên Learner Lab

Dùng root này cho bucket `devops-lab-tfstate-us-east-1` hiện có tại `us-east-1`. Trong Gate 1B.3, bucket đã được tạo và ghi vào bootstrap state. SCP của Learner Lab chặn quyền đọc Object Lock mà AWS provider dùng khi refresh `aws_s3_bucket`.

**Nghiệm thu 12/12/2026:** Gate 1B.3-R1 Recovery Apply `PASS / ACCEPTED`. Kết quả 1 Forget, 2 Import, 1 Create, 0 Update/Delete/Replace. `PutBucketVersioning` thành công và versioning `Enabled`. Bucket giữ nguyên. Bootstrap state local sau Apply có SHA-256 `41db387407889e49c7b510dab4bf83aea19aacb2e5db97d27be43a8ab80f52d0`; giữ hai backup trước Recovery ngoài Git. Quy trình Plan dưới đây ghi lại điều kiện cho lần phục hồi đã duyệt, không chạy lại cho state đã nghiệm thu.

> [!WARNING]
> Không chạy lại root `bootstrap/` hoặc saved Bootstrap Plan cũ với bucket Learner Lab này hay file state dùng cho Recovery. Sau khi Recovery bỏ địa chỉ bucket khỏi state, root cũ có thể đề xuất tạo lại bucket. Quản lý ba cấu hình S3 tiếp theo từ `bootstrap/existing-bucket/` với cùng state local ngoài Git.
>
> Không chạy Terraform với `-lock=false`. Giữ khóa state mặc định cho cả Recovery Plan và Apply. Nếu gặp lỗi khóa, dừng và xác minh tiến trình đang giữ khóa trước khi tiếp tục.

Root phục hồi dùng `aws_s3_buckets` để xác minh bucket thuộc account đã chọn trong region dự kiến. `removed` với `destroy = false` biểu diễn việc bỏ địa chỉ `aws_s3_bucket.tfstate` khỏi state khi Apply được duyệt. Terraform 1.16.6 bỏ qua refresh cho action này. Bucket được giữ nguyên, còn Terraform quản lý ba cấu hình của nó ở các địa chỉ hiện có. [Terraform removed block](https://developer.hashicorp.com/terraform/language/state/remove) · [Terraform 1.16.6, xử lý refresh khi bỏ quản lý](https://github.com/hashicorp/terraform/blob/v1.16.6/internal/terraform/node_resource_plan_orphan.go#L122-L172)

Recovery Root ghim Terraform CLI `1.16.6` trong `required_version`. Chạy `terraform version` để kiểm tra công cụ trước các lệnh Recovery. Mọi thay đổi phiên bản cần review lại cách Terraform xử lý `removed` và Plan.

## Trước khi được duyệt chạy Recovery Plan

1. Xác nhận `academy-lab` bằng STS, lấy account ID vào `TF_VAR_lab_account_id` của tiến trình Terraform và kiểm tra `HeadBucket` với expected owner. Terraform cũng kiểm tra account và danh sách bucket cùng region trước khi dùng tên bucket.
2. Dùng file bootstrap state thật đã được bảo vệ ngoài Git. `terraform state list -state=<state-gốc>` phải ghi nhận `aws_s3_bucket.tfstate` đúng ID của bucket và không có resource ngoài phạm vi. Giữ bản sao bảo toàn nguyên vẹn. Một Plan chạy trên state trống hoặc trên bản sao dự phòng không đáp ứng tiêu chí review.
3. Xác minh lại versioning chưa bật, mã hóa `AES256`, cả bốn public access block flags và các tag. Mã hóa và public access block đang tồn tại nên được khai báo import vào đúng hai địa chỉ trong Plan. Versioning sẽ được bật qua resource riêng. Quyền `PutBucketVersioning` đã qua mô phỏng trước đó, cần xác nhận khi được phép thực thi.

## Khi Plan được phê duyệt riêng

Từ root repository, dùng `AWS_PROFILE=academy-lab`, `TF_VAR_lab_account_id` đã xác minh và workspace `default`. Các biến PowerShell dưới đây trỏ tới state gốc và một đường dẫn Plan mới trong thư mục local có ACL hạn chế, bên ngoài Git.

```powershell
terraform -chdir=bootstrap/existing-bucket init -backend=false -input=false -lockfile=readonly
terraform -chdir=bootstrap/existing-bucket validate
terraform -chdir=bootstrap/existing-bucket plan -input=false -detailed-exitcode "-state=$bootstrapState" "-out=$recoveryPlan"
```

TV1 và TV2 cần đối chiếu saved Plan trước khi phê duyệt Apply riêng. Phạm vi dự kiến gồm bỏ quản lý bucket khỏi state với `destroy = false`, import cấu hình SSE-S3 và public access block, và tạo cấu hình versioning cho chính bucket đó. Dừng nếu Plan đề xuất tạo lại bucket, replace/delete, thay đổi bảo vệ hiện có, hoặc động tới object và hạ tầng chính. Recovery Apply phải dùng đúng saved Plan và cùng `-state` trỏ tới file bootstrap state gốc.

Sau Recovery Apply được duyệt, xác minh versioning `Enabled`, SSE-S3 `AES256`, cả bốn cờ public access block và đúng ba resource managed trong state. `data.aws_s3_buckets.tfstate` là bản ghi đọc metadata. Các lần quản lý S3 tiếp theo cho bucket này dùng root phục hồi cùng đường dẫn state. Luồng tạo bucket từ `bootstrap/` chỉ dùng cho môi trường chưa có bucket. Root `terraform/` đã được khởi tạo với backend riêng. Bằng chứng locking và trạng thái xác minh state object được ghi trong [báo cáo kiểm định backend](../../docs/phase2/02-state-validation.md).
