# Checklist Hoàn thiện Paper cho Hội nghị ACM A*

> **Trạng thái hiện tại:** Bản thảo khung LaTeX (`paper/main.tex`), chứng minh toán học (`paper/appendix/proofs.tex`) và codebase (`implementation/`) đã hoàn chỉnh ở mức giao thức/smoke-test. **Chưa có kết quả thực nghiệm thật nào** (`implementation/audits/result_integrity_audit.md`), và bản thảo hiện đang dùng format **ACL 2027 (`acl.sty`)** chứ chưa phải **ACM (`acmart`)**.

---

## 1. Chuyển đổi Venue & Định vị Novelty (Bắt buộc làm trước)
- [ ] **Chốt hội nghị ACM A* mục tiêu** (ví dụ: *ACM CCS*, *TheWebConf / WWW*, *ACM SIGKDD*, hoặc *ACM FAccT*) và ghi nhận:
  - [ ] Deadline nộp bài (Abstract & Full paper), múi giờ AoE.
  - [ ] Giới hạn trang nội dung (thường 9–12 trang `sigconf` không tính References/Appendices).
  - [ ] Chính sách ẩn danh (Double-blind), Artifact Evaluation, và Ethics/Broader Impact.
- [ ] **Chốt định vị Novelty theo `paper/_backup/audit/novelty_check.md`:**
  - [ ] Không claim *"phát minh cơ chế nhúng fictitious facts + output-only QA"* (đã bị Cui et al., Findings of ACL 2025 công bố).
  - [ ] Nhấn mạnh đóng góp **evaluation-first**: đo lường 4 họ canary (lexical, stylistic, semantic, structural) dưới 5 phép laundering của **bên thứ ba độc lập** (bao gồm summary & VI–EN–VI) và **adaptive filtering** (strict/selective fact-check + dedup), tách bạch *text-stage retention* vs. *model-stage recall*.
- [ ] **Chốt 9 quyết định mở của tác giả** (`implementation/audits/implementation_gaps.md`):
  - [ ] Chọn họ canary cho Table 2 (`Paired fact audit`) và `Fig. rq2` (code hiện đặt `semantic`).
  - [ ] Chốt quy tắc xử lý đa kiểm định cho Table 1 (descriptive per-test $\alpha = 0.01$ hay Bonferroni/Holm).
  - [ ] Làm rõ thuật ngữ *"black-box fact QA"* ở Section 8 (là Cui-style hay Paired fact audit).
  - [ ] Quyết định vị trí đưa số liệu **Gap study** (`gap.csv`, Section 4) vào bảng/hình cụ thể trong bài.
  - [ ] Xác nhận các hằng số từ scaffold: seeds `[41, 79, 137]`, `panel.draws: 200`, `bootstrap_draws: 2000`, `bootstrap_seed: 178`.
  - [ ] Chốt ngưỡng dedup (mặc định `0.8`) và `max_repeats: 1` sau khi chạy pilot.
  - [ ] Chốt rule ngưỡng $\tau$ cho Gap study (code: conformal 1% quantile trên calibration negatives).
  - [ ] Bổ sung schema đầu ra cho **coherence** và **conspicuity** (Appendix B) nếu báo cáo trong RQ3.
  - [ ] Xác nhận thống kê đo độ đồng thuận annotator (code: Krippendorff's ordinal $\alpha$).

---

## 2. Dữ liệu & Thủ tục Đạo đức (Blockers cho mọi thí nghiệm)
- [ ] **Soạn & kiểm duyệt Owner Corpus** (`pairs.jsonl` theo `implementation/docs/data_format.md`):
  - [ ] 64 cặp đối xứng cho mỗi họ (4 họ $\times$ 64 = 256 cặp), cân bằng EN/VI (32 cặp EN, 32 cặp VI mỗi họ).
  - [ ] Mỗi ứng viên có 3 prompt độc lập + danh sách alias hợp lệ + 1 neutral fact/tài liệu.
  - [ ] Chạy *blind fluency preflight* để đảm bảo câu hỏi không làm lộ đáp án.
  - [ ] Khóa registry ghép cặp và dữ liệu pilot (không để lọt vào tập train/cache).
- [ ] **Soạn 256 tài liệu gốc thụ động** (*passive held-out originals*) cho Gap study và passive baselines.
- [ ] **Soạn văn bản neutral không đánh dấu** (*neutral owner text*) để bù đủ token quota khi packing.
- [ ] **Chuẩn bị lát cắt Dolma filler (~100M tokens/arm, tách biệt):**
  - [ ] Kiểm tra license/điều khoản nguồn.
  - [ ] Lọc bỏ canary strings và các bản trùng lặp với owner corpus; lưu manifest.
- [ ] **Xây dựng bộ bằng chứng cố định** (*fixed authorized evidence collection*) cho arm adaptive fact-check (`strict` và `selective`).
- [ ] **Thủ tục Human-Subjects (IRB / Ethics Review):**
  - [ ] Xin xác nhận miễn trừ hoặc phê duyệt IRB cho nghiên cứu 720 lượt đánh giá readability.
  - [ ] Chuẩn bị biểu mẫu consent, chính sách thù lao, quyền rút lui, và quy trình lưu trữ ẩn danh.
  - [ ] Tuyển **2 annotator song ngữ EN/VI** để chấm *text-stage retention* ($S$) và phân loại lỗi *model-stage*.

---

## 3. Models, Prompts & Baselines Thật
- [ ] **Tải và ghim snapshot mô hình trên máy chủ chạy thực nghiệm:**
  - [ ] `Qwen/Qwen2.5-0.5B` và `Qwen/Qwen2.5-1.5B` (lưu local, thay `PIN_BEFORE_RUN` trong `configs/default.yaml` bằng commit hash cố định).
- [ ] **Ghim dịch vụ Rewrite (`Val GPT-4o-mini`):**
  - [ ] Chốt serving identifier / snapshot version chính xác.
  - [ ] Xác nhận điều khoản data-use của nhà cung cấp (không lưu trữ/train lại dữ liệu gửi lên).
  - [ ] Thiết lập job chạy offline đọc từ `rewrite_requests.jsonl` và ghi ra `rewrite_responses.jsonl`.
- [ ] **Thay thế prompt mô tả trong `methods/launder.TRANSFORMS`:**
  - [ ] Điền **verbatim fixed prompts** của LaunderBench cho 3 phép: lexical, syntactic, discourse.
  - [ ] Khóa prompt cho *within-language summary* và *VI–EN–VI round trip* trên tập pilot.
- [ ] **Tích hợp 4 external baselines thật** trong `baselines/external_wrappers.py`:
  - [ ] Sparse token audit (LCS, anchor `#30534`) — xác nhận endpoint hỗ trợ continuation yêu cầu.
  - [ ] Random-sequence watermark (Wei et al. 2024) — train trên corpus khớp ngân sách token.
  - [ ] STAMP-style keyed rephrasings (Rastogi et al. 2025).
  - [ ] Cui-style fact QA (Cui et al. 2025).
- [ ] **Kiểm chứng passive baselines** (`LaunderBench loss`, `reference-loss`, `Min-K%++ 20%`) so với code tham chiếu gốc.

---

## 4. Pilot Run & Kiểm định Calibration
- [ ] **Chạy `pytest -q` trên môi trường GPU** (đảm bảo 100% unit test pass trước khi chạy thật).
- [ ] **Chạy Pilot (1 arm, 1 seed):**
  - [ ] Đo peak VRAM và throughput thực tế trong `training_run.json` để thay thế ước lượng `1–3 ngày/run`.
  - [ ] Kiểm tra base model (`0.5B` và `1.5B`) có tuân thủ tốt format trả lời 1 dòng (first-line extraction) khi query output-only hay không.
  - [ ] Kiểm tra **null calibration** trên arm *filler-only* (FPR thực nghiệm phải $\le 1\%$).
  - [ ] Chốt ngưỡng dedup và `max_repeats` dựa trên tài liệu pilot.

---

## 5. Thực nghiệm Chính & Đánh giá Con người
- [ ] **Chạy RQ1 (`configs/rq1.yaml`):** 21 runs (5 phép laundering + identity + filler $\times$ 3 seeds).
- [ ] **Chạy RQ2 (`configs/rq2.yaml` & `configs/ablations/count.yaml`):** tái sử dụng checkpoint `summary` & `filler` từ RQ1, đánh giá nested panels $n \in \{7, 8, 12, 16, 24, 32, 48, 64\}$.
- [ ] **Chạy Ablations & Sensitivity:**
  - [ ] `configs/ablations/dose.yaml`: 6 runs ($q \in \{0.001, 0.01\}$).
  - [ ] `configs/ablations/model_size.yaml`: 9 runs (`Qwen2.5-1.5B`: summary, identity, filler $\times$ 3 seeds).
  - [ ] `configs/sensitivity/one_prompt.yaml` (evaluation-only) và `configs/sensitivity/fixed_volume.yaml` (6–9 runs tùy cấu hình corpus).
- [ ] **Chạy Adaptive Filtering (`configs/adaptive.yaml`):** 9 runs (`dedup`, `strict`, `selective` $\times$ 3 seeds).
- [ ] **Chạy Baselines & Gap Study:** `configs/baselines.yaml` (9 runs proactive baselines + passive scoring) và `configs/gap.yaml`.
- [ ] **Chấm điểm con người:**
  - [ ] Hoàn thành chấm *text-stage retention* ($S$) bởi 2 annotator song ngữ & adjudicate trước khi unblind.
  - [ ] Hoàn thành 720 lượt chấm *readability* (120 tài liệu $\times$ 3 lượt/biến thể) $\rightarrow$ chạy `configs/rq3.yaml`.

---

## 6. Hoàn thiện Bản thảo ACM (`acmart`) & Kiểm tra Cuối
- [ ] **Export số liệu thật vào LaTeX:**
  - [ ] Chạy `python scripts/export_for_paper.py --input outputs/real_* --paper-dir ../paper`.
  - [ ] Xác minh các file trong `paper/results/` đều có nguồn gốc từ `real_experiment` (`kind=measured`).
- [ ] **Cập nhật nội dung bài báo:**
  - [ ] Thay toàn bộ các câu placeholder *"Empirical estimates are pending"* ở Abstract, RQ1, RQ2, RQ3, Table 1, Table 2, và `Fig. rq1–rq3`.
  - [ ] Viết phân tích sâu về **trade-off giữa giữ tiện ích nguồn (neutral fact retention) và khả năng sống sót của canary** dưới adaptive filtering.
  - [ ] Cập nhật Discussion & Limitations phản ánh đúng giới hạn thực tế (transportability sang API có retrieval/session memory).
- [ ] **Chuyển đổi Template sang ACM `acmart`:**
  - [ ] Thay `\documentclass[11pt]{article}` + `\usepackage[review]{acl}` bằng `\documentclass[sigconf,anonymous,review]{acmart}` (hoặc option theo đúng hội nghị ACM A*).
  - [ ] Xóa `acl.sty`, `acl_natbib.bst`; thêm `\begin{CCSXML}...\end{CCSXML}`, `\ccsdesc`, `\keywords`.
  - [ ] Biên dịch sạch bằng `pdflatex` + `bibtex` (0 undefined citations/references, 0 overfull/clipping trên hình TikZ/PGFPlots).
- [ ] **Kiểm tra Citation & Anonymity cuối cùng:**
  - [ ] Kiểm tra trạng thái xuất bản mới nhất của 2 bản ẩn danh ICLR 2027 (`hXHhXyZMor`, `70mhG1dA8H`) và các preprint (`SIGIL`, `Huang et al.`) trong `paper/audit/citation_todo.md`.
  - [ ] Rà soát ẩn danh 2 chiều (tác giả, đường dẫn nội bộ, URL GitHub, metadata PDF).
  - [ ] Chuẩn bị gói artifact ẩn danh (`ARTIFACT_APPENDIX.md`) nếu hội nghị có vòng Artifact Evaluation.
