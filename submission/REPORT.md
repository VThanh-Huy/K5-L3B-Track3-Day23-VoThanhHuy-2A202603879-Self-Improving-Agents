# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | _(điền)_ |
| Lý do chọn ngưỡng trước val | Lựa chọn các ngưỡng mặc định trước khi tạo ứng viên v1 nhằm đảm bảo quá trình đánh giá khách quan. Baseline v0 đạt 9/20 tác vụ dev (45%), với ba cụm lỗi lặp liên quan đến đầu vào rỗng, thứ tự phần tử và điều kiện biên của cửa sổ tính toán.

Yêu cầu cải thiện ròng ít nhất 4 tác vụ trên tập validation gồm 40 tác vụ tương ứng với mức tăng tối thiểu 10 điểm phần trăm. Giới hạn số tác vụ hồi quy ở mức 2, không chấp nhận hồi quy trên tác vụ protected hoặc lỗi critical. Mức tăng token tối đa 20% giúp kiểm soát chi phí thực thi.

Do kích thước tập validation còn hạn chế, không bắt buộc kiểm định McNemar phải đạt ý nghĩa thống kê, nhưng vẫn báo cáo p-value và khoảng tin cậy. Smoke test phải đạt 3/3 để đảm bảo an toàn khi triển khai.|
| Có dùng ứng viên mẫu hoặc sửa tay không | _(điền)_ |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Cấu hình khóa, ứng viên và cụm dev | _(điền)_ |
| Dự đoán, bảng ghép cặp và thống kê | _(điền)_ |
| Token, quyết định và rollback | _(điền)_ |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | _(điền)_ |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | _(điền)_ |
| Δpass và Δtoken: dự đoán so với đo thật | _(điền)_ |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | _(điền)_ |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | _(điền)_ |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | _(điền)_ |
| Bước tiếp theo và cách kiểm chứng | _(điền)_ |
