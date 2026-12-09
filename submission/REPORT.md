# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | mock; model: qwen/qwen3-coder-30b-a3b-instruct. Chạy offline, không sử dụng API key. Môi trường Ubuntu 24.04.3 LTS trên WSL2, Python 3.12.3. Hai nhánh validation chạy trong cùng điều kiện đã khóa. |
| Lý do chọn ngưỡng trước val | Baseline v0 đạt 9/20 task dev (45%). Chọn cải thiện ròng tối thiểu 4/40 task, tương đương 10 điểm phần trăm. Giới hạn hồi quy ở 2 task, không chấp nhận hồi quy protected hoặc lỗi critical. Giới hạn tăng token 20% nhằm kiểm soát chi phí. Không bắt buộc significance do kích thước mẫu hạn chế, nhưng vẫn báo cáo McNemar và khoảng tin cậy 90%. Smoke test yêu cầu 3/3. Các ngưỡng được khóa và commit tại CP2 trước khi tạo candidate. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng ứng viên mẫu (used_example=false). Không sửa tay candidate sau khi sinh (edited_by_human=false). Lesson được xây dựng từ dữ liệu dev, có ChatGPT hỗ trợ diễn đạt và lập trình. Candidate chỉ thay đổi system_prompt.md và được khóa tại CP3 trước khi chạy validation. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | e2af3dc5a9ead18d62633a44ffa12c9d305091cd3e74f4fa3d55b6bfe1d81bc2 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15 pp |
| Dự đoán Δtoken | 10 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 10 / 2 / 10 |
| Hồi quy protected | 0 |
| Δpass | 20,00 pp |
| McNemar exact p | 0,0386 |
| Khoảng tin cậy 90 % | 5,00 đến 32,50 pp |
| Δtoken | 20,38 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu thứ nhất yêu cầu kiểm tra edge cases, empty input và invalid sizes, dựa trên cụm chunk:edge_empty gồm dev-chunk-50ce085b3a, dev-chunk-5a0b7d48d0 và dev-chunk-f227677edf. Cả ba vượt qua visible test nhưng thất bại ở evaluator. Issue yêu cầu từ chối đầu vào rỗng và kích thước không dương. Câu thứ hai yêu cầu giữ encounter order khi dedupe, dựa trên dev-dedupe-0ca8583033, dev-dedupe-8b4a15e2ea và dev-dedupe-d3da4beb4a; đồng thời kiểm tra window size dựa trên dev-moving-average-67f4d2b7bd, dev-moving-average-e03ee8f35c và dev-moving-average-fb26dc304b. Các task này đều vượt visible test nhưng thất bại ở evaluator với edge_order hoặc edge_window. Câu cuối yêu cầu kiểm tra toàn bộ function contract, nhằm hạn chế việc chỉ sửa đủ để vượt qua visible test. Nguyên nhân được nêu là giả thuyết dựa trên trace dev, không phải kết luận đã xác minh hoàn toàn về cơ chế bên trong agent. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Quyết định REJECT, exit code 1. Candidate có b=10, c=2, cải thiện ròng 8 task, vượt ngưỡng tối thiểu 4. Số hồi quy 2 bằng giới hạn cho phép. Hồi quy protected=0 và critical=0 đều đạt. McNemar exact p=0.03857421875; không bắt buộc significance theo PREREG. Tuy nhiên token tăng 20.37830886293002%, vượt giới hạn 20% khoảng 0.3783 điểm phần trăm. Đây là điều kiện duy nhất không đạt. Vì vậy không release v1, giữ ACTIVE=v0 và thực hiện rollback drill trên registry tạm. Rollback đạt smoke 3/3, state_restored=true và incompatible_blocked=true. |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán Δpass=15 pp, thực tế=20 pp, cao hơn dự đoán 5 pp. v0 đạt 20/40 (50%), v1 đạt 28/40 (70%), cải thiện ròng 8 task thay vì 6 task dự đoán. Dự đoán Δtoken=10%, thực tế=20.3783%, cao hơn dự đoán 10.3783 điểm phần trăm. Token trung bình tăng từ 466.55 lên 561.625 mỗi task. Khoảng tin cậy bootstrap 90% của Δpass là [5.0, 32.5] pp. Chất lượng cải thiện tốt hơn kỳ vọng nhưng chi phí token bị đánh giá thấp. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Có 10 task cải thiện: dedupe 5, merge_config 1, normalize_name 1, paginate 1, parse_ts 1 và round_money 1. Dedupe là nhóm hưởng lợi rõ nhất, phù hợp với giả thuyết về encounter order từ dev. Hai task hồi quy là val-normalize-name-af7c3eb6af và val-round-money-8efec29567, đều không thuộc protected. Normalize_name và round_money mỗi nhóm có một task cải thiện và một task hồi quy. Không quan sát thấy flip ở chunk và moving_average dù hai nhóm này xuất hiện trong lesson. Do đó chưa thể khẳng định candidate đã giải quyết toàn bộ các lỗi mục tiêu. Chỉ từ bảng flip chưa thể kết luận nguyên nhân cụ thể gây hồi quy; cần phân tích thêm trong một vòng nghiên cứu độc lập. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Validation chỉ gồm 40 task, nên một task thay đổi kết quả tương đương 2.5 pp. Khoảng tin cậy 90% còn rộng, từ 5.0 đến 32.5 pp. Nếu thử nhiều candidate rồi chọn bản có điểm val cao nhất, val sẽ trở thành dữ liệu phục vụ lựa chọn và tạo thiên lệch lạc quan. Vòng này chỉ sử dụng một candidate đã khóa trước khi đo val. Tuy nhiên mock mode mô phỏng hành vi agent và không đại diện đầy đủ cho LLM thực tế. Không thể suy rộng kết quả này thành hiệu năng chắc chắn trên dữ liệu mới hoặc model live. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. Chưa có kết quả held-out của v0 và candidate v1. Cần đánh giá cả hai cấu hình đã khóa trên tập held-out độc lập để xác định khả năng tổng quát hóa và nguy cơ overfit. Không sử dụng val để suy ra điểm held-out. |
| Bước tiếp theo và cách kiểm chứng | Giữ nguyên v0 vì v1 vi phạm giới hạn token đã đăng ký. Không thay đổi PREREG, candidate hoặc bằng chứng của vòng đánh giá hiện tại. Trong một vòng thử nghiệm mới, đề xuất instruction ngắn gọn hơn, giảm nội dung lặp, giữ yêu cầu về edge cases và toàn bộ function contract. Đặt giả thuyết rằng có thể duy trì cải thiện chất lượng với mức tăng token không quá 20%. Đăng ký ngưỡng và khóa candidate mới trước khi đánh giá trên một tập độc lập chưa dùng để chọn candidate. So sánh theo cặp, kiểm tra hồi quy protected, critical, token, McNemar và bootstrap CI. Chỉ release khi mọi ngưỡng đều đạt, có phê duyệt của con người và smoke test thành công. |
