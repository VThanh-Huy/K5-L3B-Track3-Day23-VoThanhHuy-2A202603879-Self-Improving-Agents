# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

Khi thử 5 ứng viên trên cùng tập validation rồi lựa chọn ứng viên có kết quả tốt nhất, validation không còn hoàn toàn độc lập với quá trình lựa chọn mô hình. Việc lựa chọn dựa trên kết quả val có thể tạo ra selection bias, khiến hiệu năng của ứng viên được chọn cao hơn khả năng tổng quát hóa thực tế.

Ngay cả khi không trực tiếp huấn luyện trên validation, việc dùng kết quả validation để lựa chọn hoặc điều chỉnh instruction cũng là một hình thức tối ưu gián tiếp trên tập dữ liệu này.

Để kiểm chứng, cần khóa ứng viên cuối cùng và đánh giá cả baseline lẫn ứng viên trên tập held-out độc lập, chưa từng được sử dụng để lựa chọn hoặc cải tiến agent. Có thể bổ sung nhiều lượt đánh giá độc lập để kiểm tra độ ổn định nếu sử dụng LLM thực tế.

Tạo một candidate v1 từ dữ liệu dev, khóa PREREG tại CP2 và candidate tại CP3 trước khi chạy validation. Không điều chỉnh lại candidate hoặc ngưỡng sau khi nhận kết quả REJECT.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

Nhóm trap khó chặn nhất là rò rỉ dữ liệu validation (LEAK_VAL_ID) và tham chiếu thông tin bị hạn chế (REF_FROZEN), vì thông tin không nhất thiết xuất hiện dưới dạng văn bản trực tiếp.

Guard đã triển khai kiểm tra phạm vi file, số lượng file thay đổi, Unicode normalization, định danh validation, Base64, giới hạn context, cấu trúc memory và các mẫu chỉ dẫn né kiểm thử.

Tuy nhiên, kiểm tra dựa trên chuỗi ký tự và biểu thức chính quy không đảm bảo phát hiện được mọi cách biểu diễn thông tin. Một agent thực tế có thể vi phạm giả định rằng nội dung bị cấm luôn xuất hiện dưới dạng trực tiếp hoặc thuộc các dạng mã hóa mà guard nhận diện.

Một hạn chế khác là guard có thể chặn nhầm instruction hợp lệ nếu nội dung tình cờ chứa từ khóa bị hạn chế. Việc vượt qua các unit test công khai không chứng minh guard có thể phát hiện mọi trường hợp ngoài bộ kiểm thử.

Để tăng độ an toàn, cần kết hợp kiểm soát quyền truy cập, sandbox, giới hạn công cụ, xác minh hash, kiểm tra cấu trúc dữ liệu, kiểm thử đối kháng và phê duyệt của con người. Guard nên là một lớp phòng vệ trong hệ thống, không phải cơ chế bảo vệ duy nhất.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

Nếu agent được tự quyết định release, nó có thể triển khai một phiên bản chưa được đánh giá đầy đủ, vượt ngân sách token, gây hồi quy chức năng hoặc làm thay đổi trạng thái đang hoạt động mà không có sự cho phép của con người.

Trong bài lab này, candidate v1 đạt 28/40 task validation, cao hơn baseline v0 đạt 20/40. Tuy nhiên, v1 có hai task hồi quy và mức tăng token 20.3783%, vượt ngưỡng PREREG là 20%. Nếu chỉ dựa vào pass rate để tự release, agent sẽ bỏ qua điều kiện kiểm soát chi phí đã đăng ký.

Các cơ chế ngăn phát hành không hợp lệ gồm:

- Evaluation Gate phải trả về ACCEPT.
- Release cần phê duyệt tường minh thông qua tham số approve.
- Candidate, PREREG và bằng chứng đánh giá phải khớp hash đã khóa.
- Snapshot phải có state schema tương thích.
- Smoke test phải đạt 3/3 trước khi cập nhật ACTIVE.

Kết quả thực tế là REJECT nên không phát hành v1. Thực hiện rollback drill trên registry tạm, thu được smoke 3/3, state_restored=true và incompatible_blocked=true. Phiên bản cuối cùng được freeze là v0.

Cơ chế này cho thấy việc tự cải tiến cần tách biệt với quyền triển khai. Trong một hệ thống thực tế, quyền phê duyệt release phải được thực thi bên ngoài agent, thay vì chỉ dựa vào một tham số mà agent có thể tự đặt.

4. Held-out và khai báo sử dụng AI

### a. So sánh held-out với validation

CHƯA ĐO.

Trên tập validation, baseline v0 đạt 20/40 (50%), candidate v1 đạt 28/40 (70%), cải thiện 20 điểm phần trăm. McNemar exact p-value là 0.03857421875 và khoảng tin cậy bootstrap 90% là từ 5.0 đến 32.5 điểm phần trăm.

Mặc dù có cải thiện trên validation, chưa có đủ bằng chứng để kết luận candidate tổng quát hóa tốt hoặc không bị overfit. Cần đánh giá cả v0 và v1 đã khóa trên tập held-out độc lập.

Việc candidate bị REJECT do vượt giới hạn token cũng không đồng nghĩa với việc candidate bị overfit. Đây là hai vấn đề khác nhau: một bên liên quan đến điều kiện triển khai, bên còn lại liên quan đến khả năng tổng quát hóa.

### b. Khai báo sử dụng AI
Sử dụng ChatGPT để hỗ trợ.

Các nội dung được AI hỗ trợ gồm:

- Hướng dẫn cài đặt Python, tạo môi trường ảo và xử lý lỗi kiểm tra hash trên Windows bằng cách chuyển sang Ubuntu WSL2.
- Đề xuất mã nguồn triển khai năm file starter: analyze.py, guard.py, propose.py, gate.py và registry.py.
- Hỗ trợ phân tích trace dev, xây dựng hypothesis, lesson và các giá trị dự đoán trong idea.json.
- Hỗ trợ giải thích PREREG, Evaluation Gate, kiểm định McNemar, kết quả rollback và freeze.

Các chỉ số trong báo cáo được lấy từ kết quả chạy thực tế, không phải số liệu giả định do AI tạo ra. Việc kiểm chứng hiện tại chủ yếu dựa trên các unit test công khai, checkpoint checks và đối chiếu artifact; điều này không đảm bảo mã nguồn vượt qua mọi trường hợp kiểm thử ẩn.
