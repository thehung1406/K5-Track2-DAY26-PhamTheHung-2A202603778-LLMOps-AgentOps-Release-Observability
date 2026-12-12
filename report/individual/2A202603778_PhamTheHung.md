# Báo cáo cá nhân · Day26 Release gate — PhamTheHung-2A202603778

## 1. Thông tin

- **Họ tên:** Phạm Thế Hùng
- **MSSV (trùng `student.yaml`):** `2A202603778`
- **Email:** `26ai.hungpt5@vinuni.edu.vn`
- **Link repository:** https://github.com/thehung1406/K5-Track2-DAY26-PhamTheHung-2A202603778-LLMOps-AgentOps-Release-Observability
- **Dataset version:** `ds-46a8ebdccf` (main, 20 tickets) · `ds-811e83f196` (peak, 20 tickets)
- **Hệ điều hành / Python:** Windows 11 (`Windows-10-10.0.26300-SP0`) · Python `3.11.9`

---

## 2. CP1 — Trace agent ADK

### 4 trace đã chạy (`src/part1_adk_tracing.py`, model `gemini-3.5-flash-lite`, user `2A202603778`)
1. **Example 1 — Hello world agent có span tool `say_hello`:**
   - Trace ID: `e37631716b5e8cfadd49e74bc4443b03`
   - Cây span ghi nhận: `CHAIN invocation [hello_app]` → `AGENT agent_run [hello_agent]` → `GENERATION call_llm` → `TOOL say_hello` → `GENERATION call_llm`.
   - Bằng chứng ảnh: ![CP1 Example 1 - tool span say_hello](../../submission/evidence/cp1-ex1-tool-span.png)
2. **Example 2 — Trace có tên, tags và metadata (`hello-agent-request`):**
   - Trace ID: `f249276ed44d40d6dafef2438c27d457`
   - Thuộc tính gắn kèm: `trace_name = "hello-agent-request"`, `tags = ["google-adk", "cookbook"]`, `metadata = {"example": "named-trace"}`; có đủ span `TOOL say_hello`.
   - Bằng chứng ảnh: ![CP1 Example 2 - named trace](../../submission/evidence/cp1-ex2-named-trace.png)
3. **Example 3 — Multi-agent pipeline (`research-pipeline`):**
   - Trace ID: `c82bd282da9c76ec7e332ac2c7ed35fb`
   - Cây span ghi nhận: `CHAIN invoke_workflow research_pipeline` → `AGENT agent_run [researcher]` (`GENERATION call_llm`, lưu `output_key="research_notes"`) → `AGENT agent_run [writer]` (`GENERATION call_llm`, đọc `{research_notes}` và tóm tắt đúng nội dung).
   - Bằng chứng ảnh: ![CP1 Example 3 - research pipeline](../../submission/evidence/cp1-ex3-pipeline.png)
4. **Example 4 — Trace có score phản hồi người dùng (`adk-request`):**
   - Trace ID: `8faa104adbe27ba3ee8430f275f0e34e`
   - Cây span gồm `SPAN adk-request` bọc `CHAIN invocation [hello_app]` → `AGENT agent_run [hello_agent]` → `TOOL say_hello`; gắn score `user-feedback = 1` (`NUMERIC`, comment `"The answer was helpful."`).
   - Bằng chứng ảnh: ![CP1 Example 4 - scored trace](../../submission/evidence/cp1-ex4-scored.png)

### Vì sao Example 2 phải dùng `run_async()`?
- Langfuse dùng OpenTelemetry context (dựa trên `contextvars.ContextVar` của Python) bên trong khối `with propagate_attributes(trace_name=..., tags=..., metadata=...)` để tự động gắn thuộc tính cho mọi span sinh ra bên trong.
- Hàm đồng bộ `runner.run()` của Google ADK đẩy vòng lặp thực thi bất đồng bộ sang một thread/event-loop nền riêng; `ContextVar` không tự động truyền sang thread mới đó nên `trace_name`, `tags` và `metadata` bị mất khỏi các span của agent.
- Dùng `runner.run_async()` chạy trực tiếp trong cùng coroutine hiện tại nên giữ nguyên OTel context — nhờ đó trace `f249276ed44d40d6dafef2438c27d457` nhận đủ tên `hello-agent-request`, 2 tag `google-adk`, `cookbook` và metadata `example = named-trace`.

---

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (đăng ký trong `release/registry.json`, nhãn `production -> v1`, version trên Langfuse `v1-417e8368`).
- **Trường nằm trong digest vs không nằm trong digest:**
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools`. Đây là 4 thành phần trực tiếp quyết định đầu ra, độ trễ, chi phí và hành vi gọi tool của trợ lý; bất kỳ thay đổi nào (kể cả đổi thứ tự key lồng nhau đã được chuẩn hóa bằng `json.dumps(..., sort_keys=True)`) đều phải phản ánh qua digest để đảm bảo tính tái lập khi điều tra sự cố và rollback.
  - **Không nằm trong digest:** `name`, `description`, `commit_message`. Đây chỉ là siêu dữ liệu mô tả cho con người đọc, không ảnh hưởng hành vi runtime nên không được làm thay đổi định danh nội dung của release unit.
- **Metric baseline v1** (`submission/reports/eval-v1-417e8368.json`, dataset `ds-46a8ebdccf`):
  - `n = 20`, `scored = 20` (`judge_coverage = 100.0%`)
  - `score = 76.7%` (`category_acc = 100.0%`, `priority_acc = 75.0%`, `escalate_acc = 55.0%`)
  - `json_valid_rate = 100.0%`, `tool_error_rate = 0.0%`
  - `p95_latency_ms = 1074 ms`, `cost_per_item_usd = $0.000065`
- **Field yếu nhất và trace minh họa** (lọc trên Langfuse theo `version = v1-417e8368`):
  - **Field yếu nhất:** `escalate` chỉ đạt **55.0%** (sai 9/20 ticket), kế đến là `priority` đạt **75.0%** (sai 5/20 ticket), trong khi `category` đã đạt 100.0%. Nguyên nhân từ prompt `v1.yaml`: không định nghĩa tiêu chí phân biệt `P1`/`P2`/`P3` và không có luật khi nào `escalate = true`.
  - **Trace minh họa 1:** `T012` — trace ID `972d536c4fe25d87e131eacd9a22367c`
    - Ticket: *"màn hình 27 inch trong đơn LX257122 bị ướt và hỏng mạch, trị giá 1.200.000 đồng, cần xử lý gấp. Tôi sẽ phản ánh lên báo chí nếu tiếp tục như vậy."*
    - Gold: `category=hang_hong, priority=P1, escalate=true` · Output v1: `priority=P3, escalate=false` (bỏ sót mức khẩn cấp và rủi ro truyền thông).
  - **Trace minh họa 2:** `T030` — trace ID `fe67c21f9526b56c3d83f8b6dc2f3897`
    - Ticket: *"Nhận màn hình 27 inch sáng nay thì hộp bị móp, sản phẩm vỡ. Giá trị đơn khoảng 11.500.000 đồng, mã LX590419."*
    - Gold: `category=hang_hong, priority=P1, escalate=true` · Output v1: `priority=P1, escalate=false` (dù đã xếp P1 giá trị 11,5 triệu nhưng vẫn không chuyển cấp).
  - **Trace minh họa 3 (false positive):** `T006` — trace ID `4438a8be3379d7a1de65ddd4ab69dc40`
    - Ticket hoàn tiền 2.900.000 đồng (`priority=P2`), gold `escalate=false` nhưng v1 dự đoán nhầm `escalate=true`.
  - Ảnh Langfuse lọc theo version `v1-417e8368`:
    ![CP2 Langfuse filter v1-417e8368](../../submission/evidence/cp2-langfuse-v1.jpg)
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Khi chạy `eval --label production` (hoặc `release`/`ci`), CLI tải `release/bundles/v1.yaml`, tính lại `compute_digest` và so với `digest` (`sha256:417e8368e80dc27a`) lưu trong `release/registry.json`. Nếu lệch, hệ thống dừng ngay với thông báo: *"File release/bundles/v1.yaml đã bị sửa sau khi đăng ký: digest ... khác ... trong registry. Version là bất biến — hoàn tác thay đổi và tạo bundle mới."*
  - Cơ chế này đúng vì nếu cho sửa tại chỗ một version đã chạy production, toàn bộ lịch sử audit, trace Langfuse gắn `v1-417e8368` và thao tác rollback về v1 sẽ không còn khớp với cấu hình thực tế từng chạy.

---

## 4. CP3 — Eval gate

- **Lần `INCONCLUSIVE`:**
  - Lệnh:
    ```powershell
    python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json
    python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json
    ```
  - Kết quả: `GATE (gate-v1): INCONCLUSIVE` (exit code `2`), lưu tại `submission/evidence/cp3-gate-inconclusive.txt`.
  - Lý do: `candidate không đủ mẫu: n=10 < 15` (vi phạm `min_samples: 15` trong `policy.yaml`).
- **Lần thử với bundle `scratch/`:**
  - Bundle thử nghiệm: `scratch/v1-temp.yaml` (`sha256:b33975849fe06000`, tăng `temperature` từ `0.2` lên `1.2`).
  - Lệnh:
    ```powershell
    python src/run.py eval --bundle scratch/v1-temp.yaml
    python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-b3397584.json
    ```
  - Kết quả: `GATE (gate-v1): FAIL` (exit code `1`), lưu tại `submission/evidence/cp3-gate-scratch-temp.txt`.
  - Chi tiết 5 check:
    - `[OK ] json_valid_rate = 0.9500 >= 0.95` (chạm sát ngưỡng sàn)
    - `[OK ] tool_error_rate = 0.0000 <= 0.05`
    - `[X  ] score_drop = 0.2500 <= 0.02` (score tụt từ `76.7%` xuống `51.7%`: `cat 65%`, `pri 50%`, `esc 40%`)
    - `[OK ] p95_latency_ratio = 1.0087 <= 1.3`
    - `[OK ] cost_ratio = 0.9846 <= 2.0`
- **`INCONCLUSIVE` khác `FAIL` thế nào, vì sao không được coi là `PASS`:**
  - `FAIL` nghĩa là **đã đủ bằng chứng** và khẳng định candidate vi phạm ít nhất 1 ngưỡng chất lượng/hiệu năng/chi phí (cần sửa bundle). `INCONCLUSIVE` nghĩa là **bằng chứng chưa đủ độ tin cậy** (thiếu mẫu `n < 15`, thiếu `judge_coverage < 0.9`, hoặc thiếu metric) nên chưa thể kết luận tốt hay xấu (cần tạm dừng `paused` và sửa pipeline đánh giá/chạy lại).
  - Không được coi `INCONCLUSIVE` là `PASS` theo nguyên tắc **fail-closed**: nếu judge bị timeout hoặc bộ eval bị cắt bớt mẫu mà gate vẫn cho qua, một bundle lỗi hoàn toàn có thể lọt lên production đúng lúc hệ thống giám sát đang "mù".
- **Vì sao `score_drop` so với baseline:**
  - Nếu chỉ đặt ngưỡng tuyệt đối cố định (ví dụ `score >= 0.75`), khi production đã được cải tiến lên `93.3%`, một bản sửa làm tụt chất lượng xuống `86.7%` (mất `6.7` điểm %) vẫn sẽ lọt qua. So sánh tương đối `baseline.score - candidate.score <= 0.02` chặn được các regression âm thầm dù điểm tuyệt đối vẫn có vẻ cao.

---

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong `release/bundles/v2.yaml` (`sha256:cd10a9dc936f1605`):**
  - Giữ nguyên model `logix-mini` và tool schema `lookup_order(order_id)` để kiểm soát chi phí/độ trễ.
  - Hạ `temperature` từ `0.2` → `0.1` giúp phân loại ổn định hơn.
  - Nhắm trực tiếp vào điểm yếu CP2 (`escalate 55.0%`, `priority 75.0%`): bổ sung quy tắc phân định rõ 3 mức `P1` / `P2` / `P3`, quy tắc rõ khi nào đặt `escalate = true` (P1, hàng hỏng giá trị lớn, khách đe dọa phản ánh công khai) và 1 ví dụ JSON ngắn gọn minh họa.

- **Metric v1 → v2 (`submission/reports/rel-0f0f28e8cf-*.json`):**

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:cd10a9dc936f1605`) | Thay đổi |
|---|---:|---:|---:|
| `score` | `76.7%` | **`93.3%`** | `+16.7%` (`score_drop = -0.1667`) |
| `category / priority / escalate` | `100.0% / 75.0% / 55.0%` | **`100.0% / 95.0% / 85.0%`** | `0% / +20.0% / +30.0%` |
| `json_valid / tool_error` | `100.0% / 0.0%` | `100.0% / 0.0%` | Không đổi |
| `p95 latency` | `1074 ms` | `1142 ms` | `+6.4%` (`ratio = 1.0641 <= 1.3`) |
| `cost / item` | `$0.000065` | `$0.000090` | `+38.5%` (`ratio = 1.3846 <= 2.0`) |

- **Đánh đổi cost/latency so với giới hạn policy:**
  - Do prompt v2 dài hơn để chứa luật `priority`/`escalate` và ví dụ, `cost/item` tăng `38.5%` (`cost_ratio = 1.3846`, vẫn còn dư nhiều so với trần `2.0`) và `p95 latency` tăng nhẹ `6.4%` (`p95_latency_ratio = 1.0641`, thấp hơn nhiều mức trần `1.3`). Đổi lại độ chính xác `escalate` tăng `+30.0%` và `priority` tăng `+20.0%`, là mức đánh đổi rất có lợi.
- **Release `paused` và `promoted`:**
  - **PAUSED (`--judge-timeout 0.3`):** `release_id = rel-23a436204e` (`decision = INCONCLUSIVE`, `judge_coverage = 65.0% < 90%`, production giữ nguyên `v1`). Evidence: `submission/reports/rel-23a436204e-baseline.json`, `submission/reports/rel-23a436204e-candidate.json`, `submission/reports/rel-23a436204e-gate.json`.
  - **PROMOTED:** `release_id = rel-0f0f28e8cf` (`decision = PASS`, production dời sang `v2`). Evidence: `submission/reports/rel-0f0f28e8cf-baseline.json`, `submission/reports/rel-0f0f28e8cf-candidate.json`, `submission/reports/rel-0f0f28e8cf-gate.json`.
- **PR #1 có check `eval-gate` xanh:**
  - Pull Request: https://github.com/thehung1406/K5-Track2-DAY26-PhamTheHung-2A202603778-LLMOps-AgentOps-Release-Observability/pull/1
  - Workflow run (`gate: pass`, 6s): https://github.com/thehung1406/K5-Track2-DAY26-PhamTheHung-2A202603778-LLMOps-AgentOps-Release-Observability/actions/runs/48952378580/job/150562406976
  - Ảnh chụp PR #1 check xanh:
    ![CP4 PR1 eval-gate green](../../submission/evidence/cp4-pr1-green.png)
- **So sánh trace v1 và v2 trên cùng ticket (trong đợt promote `rel-0f0f28e8cf`):**
  - Ticket `T016` (sai địa chỉ): v1 trace `70e511cd9bd4902d942d1fef4ce216b0` sai cả `priority` và `escalate` → v2 trace `75b59b43c9a26ead6ad9037580b4fdb6` đúng cả 3 trường (`category`, `priority`, `escalate`).
  - Ticket `T030` (hàng vỡ 11,5 triệu): v1 trace `95be696f445c1035517e498250c01835` sai `escalate=false` → v2 trace `0c7a494a4ad6d18fea806c40e26410f3` sửa đúng `escalate=true`.
  - Ảnh so sánh trace v1 (`v1-417e8368`, `field_accuracy=0.33`) và v2 (`cand-cd10a9dc`, `field_accuracy=1.00`) trên ticket `T016`:
    ![CP4 Langfuse v1 vs v2 T016](../../submission/evidence/cp4-langfuse-v1-vs-v2.jpg)
    ![CP4 Langfuse v1 metadata](../../submission/evidence/cp4-langfuse-v1-metadata.png)

---

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline (UTC, đối chiếu từ `release/audit_log.jsonl`):**
  1. `2026-12-12T08:29:14Z`: Sinh `release/bundles/v3-hotfix.yaml` (`sha256:20b1ac79815bcef3`, commit message *"Đồng bộ naming camelCase theo Order API v2"*), mở PR #2 → GitHub Actions `eval-gate` **FAIL đỏ** (không merge).
  2. `2026-12-12T08:30:01Z` (`rel-3295332808`): Chạy `release` cho `v3-hotfix.yaml` → gate trả về `FAIL` → `blocked` (production giữ nguyên `v2`).
  3. `2026-12-12T08:30:08Z` (`rel-742f369cd7`): Sales ép lên gấp trong đêm → chạy `release` kèm `--override emergency-promotion-v1 --ticket INC-2601` → `override-promoted` (production chuyển sang `v3`).
  4. `2026-12-12T08:30:12Z`: Chạy `eval --label production` (`submission/reports/eval-v3-hotfix-20b1ac79.json`, version `v3-20b1ac79`) → xác nhận regression trực tiếp trên Langfuse (`tool_error_rate = 100%`, `score = 86.7%`, `p95 = 2162 ms`).
  5. `2026-12-12T08:30:16Z` (`rel-3a33723a03`): Thực hiện `rollback --to-version 2 --ticket INC-2601` → `rolled-back`, production quay về `v2` (`sha256:cd10a9dc936f1605`) trong vòng chưa tới 1 giây.

- **Thay đổi trong hotfix (`diff` với v2, lưu tại `submission/evidence/cp5-diff-v2-v3.txt`):**
  - Trường pinned duy nhất thay đổi: `['tools']`
  - Tham số của tool `lookup_order` bị đổi từ `"parameters": {"order_id": "string"}` thành `"parameters": {"orderId": "string"}`.

- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - **Trường bị đổi:** Đổi tên tham số tool schema `order_id` → `orderId` trong `v3-hotfix.yaml`, trong khi backend dịch vụ tra cứu đơn hàng vẫn yêu cầu tham số bắt buộc `order_id`.
  - **Biểu hiện trong trace (lọc theo `cand-20b1ac79` và `v3-20b1ac79`):** Mọi ticket cần tra cứu đơn đều ghi nhận span tool `lookup_order` trạng thái `ERROR` (`400 Bad Request: missing required parameter 'order_id'`), không lấy được trạng thái đơn nên đoán sai `priority` và độ trễ mỗi ticket tăng thêm ~`1020 ms` (từ ~`1140 ms` lên ~`2160 ms`):
    - Ticket `T010`: candidate trace `8028a3334dd626743fefde25c1f55448` (production trace `6d68a9ae10ea7fa97fbd8bfa63c348e7`) — `tool_error=True`, `priority` sai (v2 trước đó đúng), latency tăng `1153.3 ms → 2173.3 ms`.
    - Ticket `T016`: candidate trace `ce67c115b8b72130f23e1f4715f96d1f` (production trace `1660704d55e350376fd8b8b6177f0914`) — `tool_error=True`, `priority` sai, latency tăng `1142.3 ms → 2162.3 ms`.
    - Ticket `T043`: candidate trace `34dd690d8757051df1495500edec66df` (production trace `51057877c6add98a9325e96b89fd13fc`) — `tool_error=True`, `priority` sai, latency tăng `1120.9 ms → 2140.9 ms`.
  - **Check gate hỏng (`submission/reports/rel-3295332808-gate.json`):** 3/5 check hỏng:
    - `tool_error_rate = 1.0000` (ngưỡng `<= 0.05`)
    - `score_drop = 0.0667` (`93.3% → 86.7%`, `priority_acc` tụt `95.0% → 75.0%`, ngưỡng `<= 0.02`)
    - `p95_latency_ratio = 1.8929` (`1142 ms → 2162 ms`, ngưỡng `<= 1.3`)

- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?**
  - Với bộ chỉ số tuyệt đối trong `policy.yaml` hiện tại: `json_valid_rate = 1.0000 >= 0.95` vẫn đạt, nhưng **`tool_error_rate = 1.0000 > 0.05` vẫn sẽ bắt được lỗi này**.
  - Tuy nhiên, nếu policy chỉ kiểm tra chất lượng đầu ra bằng ngưỡng tuyệt đối thông thường (ví dụ `score >= 0.80` và `json_valid_rate >= 0.95`) mà thiếu check tương đối so với baseline, `v3-hotfix` vẫn có `score = 86.7%` và `json_valid = 100%` nên sẽ **che khuất** việc chất lượng đã tụt `6.7` điểm % (`93.3% → 86.7%`) và `p95 latency` tăng gần gấp đôi (`1142 ms → 2162 ms`, `1.89x`). Kết hợp cả ngưỡng tuyệt đối lẫn so sánh tương đối giúp nhìn rõ đầy đủ cả 3 chiều tác động (tool error, score drop, latency spike).

- **Override (`emergency-promotion-v1`) và cách kiểm soát:**
  - Đã ghi đầy đủ trong audit `rel-742f369cd7`: `ticket = INC-2601`, `reason = "Sales yeu cau phat hanh khan cap hotfix dong bo Order API v2 trong dem"`.
  - **Đề xuất kiểm soát override:** (1) Bắt buộc **dual-approval** (kỹ sư on-call + tech lead/owner xác nhận), không cho 1 cá nhân tự bấm; (2) Gắn **TTL tự động** (ví dụ 2–4 giờ) kèm cảnh báo real-time lên kênh on-call và bắt buộc mở sự cố post-mortem theo `ticket`; (3) Với các lỗi nghiêm trọng như `tool_error_rate > 0.5`, cân nhắc chặn cứng không cho phép dùng `emergency-promotion-v1`.

- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Phat hien 100% tool_error_rate tren lookup_order do doi order_id thanh orderId lam tut score va tang p95 latency" --ticket INC-2601` (`rel-3a33723a03`).
  - Thời gian thực hiện: **< 1 giây** (chỉ cần biết `to-version = 2`, `--reason`, `--ticket`).
  - **Vì sao nhanh hơn rollback code:** Vì `v2` đã được đóng gói bất biến trong `registry.json` (và mirror trên Langfuse Prompt Management), rollback chỉ là thao tác **dời con trỏ nhãn `production` từ `v3` về `v2`** — không phải revert Git, build lại container image, chạy lại pipeline CI hay deploy lại dịch vụ.

- **Phòng ngừa:**
  - Thêm bước **schema contract test** đối chiếu tên tham số trong `bundle.tools` với OpenAPI/JSON Schema thực tế của Order API trước khi mở PR.
  - Bật GitHub Branch Protection bắt buộc status check `eval-gate` phải xanh mới được merge.
  - Tách bước nâng cấp tool schema thành tương thích ngược (backend hỗ trợ cả `order_id` và `orderId` trước, rồi mới phát hành bundle mới).

- **Link PR #2 có check `eval-gate` đỏ (không merge):**
  - Pull Request: https://github.com/thehung1406/K5-Track2-DAY26-PhamTheHung-2A202603778-LLMOps-AgentOps-Release-Observability/pull/2
  - Workflow run (`gate: fail`, 7s): https://github.com/thehung1406/K5-Track2-DAY26-PhamTheHung-2A202603778-LLMOps-AgentOps-Release-Observability/actions/runs/48952475303/job/150562722945
  - Ảnh chụp PR #2 check đỏ:
    ![CP5 PR2 eval-gate red](../../submission/evidence/cp5-pr2-red.png)
  - Ảnh trace `v3-hotfix` lỗi tool `lookup_order` trên Langfuse (`8028a3334dd626743fefde25c1f55448`, `version=cand-20b1ac79`):
    ![CP5 Langfuse v3 lookup_order error](../../submission/evidence/cp5-langfuse-v3-error.png)

---

## 7. Bonus

### B1 — Canary sticky (`src/lab/canary.py`, `tests/test_my_canary.py`)
- **2 test tự viết kiểm tra:**
  1. `test_session_stays_sticky_when_percent_increases`: chọn một `session_id` có `bucket` trong `[10, 49]`, gán lần đầu ở `5%` (`stable`), sau đó tăng tỉ lệ lên `25%` và `50%` — xác nhận session vẫn giữ nguyên `stable` (test này sẽ **FAIL** nếu `assign` tính lại theo `canary_percent` mỗi lượt).
  2. `test_abort_drains_existing_canary_and_routes_new_to_stable`: xác nhận khi `abort()`, `canary_percent` về `0`, danh sách session đang ở `canary` được trả về theo thứ tự tăng dần để drain, session đang mở vẫn giữ cohort cũ cho đến khi `end_session`, còn mọi session mới đều đi `stable` kể cả khi gọi lại `set_percent`.
- **Vì sao hash ổn định theo `session_id` vẫn chưa đủ:**
  - Hash ổn định chỉ đảm bảo `bucket(session_id)` cố định (ví dụ bằng `15`), nhưng nếu mỗi lượt lại so trực tiếp `bucket(session_id) < canary_percent` khi tỉ lệ canary tăng dần `5% → 25% → 50%`, thì cùng một ticket ở lượt 1 (`15 < 5` sai → `stable`) sẽ bị đổi sang `canary` ở lượt 2 (`15 < 25` đúng → `canary`), làm lệch prompt/hành vi ngay giữa cuộc hội thoại. Do đó phải lưu cứng assignment một lần khi session bắt đầu.

### B2 — Drift đầu vào (`src/lab/drift.py`, `submission/evidence/b2-drift.txt`)
- **Kết quả lệnh `drift`:**
  - Phân phối category (bộ của tôi `ds-46a8ebdccf` → mùa cao điểm `peak`):
    - `giao_tre`: `45.0% → 57.5%`
    - `hang_hong`: `25.0% → 5.0%`
    - `sai_dia_chi`: `15.0% → 17.5%`
    - `hoan_tien`: `10.0% → 10.0%`
    - `khac`: `5.0% → 10.0%`
  - **`PSI = 0.3910` → mức `drift`** (`> 0.2`, lệch phân phối đáng kể).
- **Ảnh hưởng tới metric production dù bundle không đổi** (`submission/reports/eval-v2-cd10a9dc.json`, bundle `v2` trên dataset `ds-811e83f196`):
  - `score` giảm mạnh từ **`93.3% → 85.0%`** (`-8.3` điểm %)
  - `category_acc` tụt từ **`100.0% → 75.0%`** (`-25.0` điểm %), `priority_acc` giảm `95.0% → 90.0%`, `json_valid_rate` giảm `100.0% → 95.0%` (`escalate_acc` tăng `85.0% → 90.0%`, `p95 = 1135 ms`, `cost = $0.000090`).
  - Điều này chứng minh chất lượng production có thể suy giảm chỉ vì phân phối đầu vào đổi mùa vụ, ngay cả khi không hề deploy bundle mới.
- **Đề xuất ngưỡng cảnh báo tránh báo động giả:**
  - Chỉ tính PSI trên cửa sổ đủ cỡ mẫu tối thiểu (ví dụ `n >= 200` ticket/ngày) để tránh nhiễu thống kê ở khung giờ thấp điểm.
  - Chia 2 mức có điều kiện kéo dài (hysteresis): mức **`watch` (`0.1 <= PSI <= 0.2`)** ghi log/dashboard khi xuất hiện ≥ 2 cửa sổ liên tiếp; mức **`alert` (`PSI > 0.2`)** mới bắn cảnh báo on-call, ưu tiên gắn kèm điều kiện giảm chỉ số thực tế (như `json_valid_rate` hoặc tỷ lệ escalate/phản hồi tiêu cực) và cho phép cấu hình baseline riêng cho mùa cao điểm.

---

## 8. Khó khăn và cách xử lý

1. **Key Google API dạng `AQ.` gặp `401 ACCESS_TOKEN_TYPE_UNSUPPORTED` và `403 BILLING_DISABLED`:**
   - Nguyên nhân: Key tạo ban đầu gắn quyền *Agent Platform API* (Vertex AI), đòi bật Billing trên GCP project.
   - Cách xử lý: Bật *Generative Language API* miễn phí trên Google Cloud Console và tạo API key giới hạn riêng cho **Gemini API** → gọi thành công không cần thẻ thanh toán.
2. **Lỗi `429 RESOURCE_EXHAUSTED` ở Example 4 của CP1:**
   - Log (đã che key): `Quota exceeded for metric: generate_content_free_tier_requests, limit: 5, model: gemini-3.6-flash`.
   - Cách xử lý: Chuyển `GEMINI_MODEL=gemini-3.5-flash-lite` trong `.env` theo hướng dẫn ở `.env.example`, chạy trọn vẹn cả 4 ví dụ không lỗi.
3. **GitHub Actions không tự chạy trên PR #1 sau khi fork repo:**
   - Nguyên nhân: GitHub mặc định tạm tắt Actions trên repo fork.
   - Cách xử lý: Vào tab **Actions** bật *"I understand my workflows, go ahead and enable them"* và đẩy commit kích hoạt lại PR #1 → workflow `eval-gate` chạy và xanh.

---

## 9. Tự đánh giá

- **Điểm tự chấm theo `RUBRIC.md`:**
  - **C1 (CP1):** 10/10 *(đủ 4 trace + 4 ảnh chụp đúng cấu trúc & score, giải thích đúng cơ chế `ContextVar`/`run_async`)*
  - **C2 (CP2):** 15/15 *(digest pass, baseline v1 có trace, ảnh lọc version `v1-417e8368`, chỉ đúng field yếu nhất `escalate` 55% + 3 trace minh họa)*
  - **C3 (CP3):** 25/25 *(gate cài đủ luật biên + bằng chứng, đủ 2 log thí nghiệm INCONCLUSIVE & FAIL)*
  - **C4 (CP4):** 20/20 *(v2 cải thiện +16.7% score với `logix-mini`, đủ audit `paused` + `promoted`, PR #1 xanh + ảnh so trace v1/v2)*
  - **C5 (CP5):** 20/20 *(PR #2 đỏ + ảnh trace lỗi `lookup_order`, đủ audit `blocked` + `override-promoted` + `rolled-back`, điều tra root cause `order_id -> orderId` kèm 3 cặp trace)*
  - **C6 (Báo cáo & nộp bài):** 10/10 *(đúng quy ước đặt tên repo & báo cáo, đủ ảnh bằng chứng, không lộ key)*
  - **Bonus B1 + B2:** 10/10 *(đủ code `canary.py`, `drift.py`, 2 test `test_my_canary.py`, log `drift` và eval `peak`)*
- **Điều học được nhiều nhất:** Sự khác biệt thực tế giữa "điểm tuyệt đối có vẻ ổn" với "regression so với baseline", lý do `INCONCLUSIVE` phải fail-closed thay vì cho qua, và tốc độ khôi phục sự cố khi tách riêng version bất biến với nhãn `production` di động.

---

## 10. Tài liệu tham khảo

- Slide bài giảng Day26 (LLMOps & AgentOps — Release & Observability), `README.md`, `CHECKPOINTS.md`, `RUBRIC.md` trong repo đề bài.
- Langfuse Documentation — Google ADK OpenTelemetry Integration Cookbook: https://langfuse.com/docs/integrations/google-adk
- **Công cụ AI đã dùng:** Antigravity (trợ lý lập trình AI) hỗ trợ đọc hiểu cấu trúc repo, gợi ý cài đặt các hàm TODO (`part1_adk_tracing.py`, `bundle.py`, `gate.py`, `release.py`, `canary.py`, `drift.py`), gỡ lỗi API key Gemini / rate limit 429, kiểm tra đối chiếu số liệu từ các report JSON do CLI sinh ra và biên tập cấu trúc báo cáo. Toàn bộ lệnh chạy thực tế, số liệu, trace Langfuse và PR GitHub đều sinh trực tiếp từ MSSV `2A202603778` trên repo cá nhân.
