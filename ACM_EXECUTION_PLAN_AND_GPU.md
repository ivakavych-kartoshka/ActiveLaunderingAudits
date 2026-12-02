# Kế hoạch Hoàn thiện & Yêu cầu GPU cho Hội nghị ACM A*

Tài liệu này tổng hợp **yêu cầu phần cứng/GPU chính xác** (trích xuất từ `implementation/configs/default.yaml`, `implementation/src/active_laundering_audits/methods/pretrain_gpu.py`, và `implementation/docs/ec2_experiment_guide.md`) cùng **lộ trình thực thi từng bước** để hoàn thiện bài báo.

---

## 1. Yêu cầu GPU, Phần cứng & Hạ tầng Chi tiết

### A. Yêu cầu Kiến trúc GPU (Bắt buộc)
Theo `implementation/src/active_laundering_audits/methods/pretrain_gpu.py` (dòng 35–36):
```python
if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
    raise RuntimeError("The registered configuration requires a CUDA bfloat16 GPU")
```
- **Kiến trúc bắt buộc:** **NVIDIA Ampere trở lên** (hỗ trợ phần cứng `bfloat16` nguyên bản), ví dụ:
  - **Tầm trung:** RTX 3090 / RTX 4090 (24 GB), NVIDIA A10G (24 GB), NVIDIA L4 (24 GB).
  - **Tầm cao:** NVIDIA A100 (40 GB / 80 GB), L40S (48 GB), H100 (80 GB).
- **KHÔNG dùng được:** NVIDIA V100 (Volta) hoặc T4 (Turing) vì không hỗ trợ native `bf16` chuẩn như yêu cầu kiểm tra của `torch.cuda.is_bf16_supported()`.

### B. Cấu hình Huấn luyện & Yêu cầu VRAM theo Kích thước Model
Mỗi training run đều thực hiện **full-parameter continued pretraining** (`bf16=True`, `gradient_checkpointing=True`, optimizer `adamw_torch`, `sequence_length=512`, `per_device_batch_size=2`, `gradient_accumulation_steps=16`, `total_tokens=100,000,000` $\approx$ 195,313 sequences $\approx$ 6,104 optimizer steps):

| Model | Số runs | VRAM ước tính (EC2 Guide) | GPU Khuyến nghị |
|---|---:|---|---|
| **Qwen2.5-0.5B** | **45 runs** (RQ1, Dose, Adaptive, Baselines) + Sensitivity | ~8–16 GB | **24 GB VRAM** (A10G / L4 / RTX 3090 / RTX 4090) — dùng `g5.xlarge` hoặc `g6.xlarge` trên AWS |
| **Qwen2.5-1.5B** | **9 runs** (`ablations/model_size.yaml`: 3 arms $\times$ 3 seeds) | ~20–40 GB (do AdamW fp32 states cho full-param) | **40–48 GB VRAM** (A100-40GB / L40S-48GB) — dùng `g6e.xlarge` hoặc `p4d` / `A100` |

> **Lưu ý:** Cần chạy **1 Pilot Run** để ghi nhận `peak_allocated_bytes` và `elapsed_seconds` thực tế trong `training_run.json` trước khi thuê hàng loạt GPU.

### C. Tổng khối lượng Training Runs & Thời gian ước tính
Theo `implementation/docs/ec2_experiment_guide.md`, lưới thực nghiệm chính gồm **54 training runs** (chưa tính `sensitivity/fixed_volume.yaml`):

| Config | Số Training Runs | Ghi chú |
|---|---:|---|
| `configs/rq1.yaml` | **21** | 5 phép laundering + identity + filler $\times$ 3 seeds (`0.5B`) |
| `configs/rq2.yaml` | **0** | Tái sử dụng checkpoint `summary` + `filler` từ RQ1 (chỉ chạy inference/query) |
| `configs/ablations/dose.yaml` | **6** | $q \in \{0.001, 0.01\}$ trên `summary` $\times$ 3 seeds (`0.5B`) |
| `configs/ablations/model_size.yaml` | **9** | `summary`, `identity`, `filler` $\times$ 3 seeds (`1.5B`) |
| `configs/ablations/count.yaml` | **0** | Đánh giá nested panels trên checkpoint RQ2 |
| `configs/adaptive.yaml` | **9** | `dedup`, `strict`, `selective` $\times$ 3 seeds (`0.5B`) |
| `configs/baselines.yaml` | **9** | Proactive baselines (Wei, STAMP, Cui) $\times$ 3 seeds (`0.5B`) |
| `configs/sensitivity/fixed_volume.yaml` | **6–9** | Cần corpus riêng cho mỗi mức unique pairs (`[16, 32, 64]`) |
| `configs/gap.yaml`, `one_prompt.yaml`, `rq3.yaml` | **0** | Inference / Evaluation only |
| **Tổng cộng** | **54 runs** (+6–9 sensitivity) | Ngân sách kế hoạch: **1–3 GPU-days / run** $\rightarrow$ **54–162 single-GPU days** |

### D. Khuyến nghị Chiến lược Thuê/Chạy GPU
- **Không chạy tuần tự trên 1 GPU** (sẽ mất 2–5 tháng).
- **Chạy song song 4–8 GPU:**
  - Dùng **4–6 GPU 24 GB** (A10G / L4 / RTX 4090) chạy song song cho 45 runs `0.5B` (xong trong **~1–2 tuần**).
  - Dùng **1–2 GPU 40–48 GB** (L40S / A100) chạy song song 9 runs `1.5B` (xong trong **~1 tuần**).
- **Lưu trữ (Disk) & Network:**
  - Mỗi checkpoint `0.5B` (~1 GB trọng số + optimizer nếu lưu epoch) + `1.5B` (~3 GB) $\times$ 60+ runs + packed `tokens.npy` (100M int64 tokens $\approx$ 800 MB/arm) + Dolma slice $\rightarrow$ Cần tối thiểu **500 GB – 1 TB SSD (NVMe/EBS)**.
  - **Chi phí API Rewrite (Val GPT-4o-mini):** Dùng để rewrite offline 64 cặp/họ $\times$ 4 họ $\times$ 5 phép (+ 2-pass cho VI–EN–VI và fact-check). Chi phí API khá nhỏ (vài chục USD), nhưng bắt buộc có key hợp lệ và pin exact serving ID.

---

## 2. Kế hoạch Thực thi Theo Tuần (6–7 Tuần tới khi Nộp bài)

### Tuần 1: Chốt Venue ACM A*, Author Decisions & Thủ tục
1. **Chốt hội nghị ACM A\*** (VD: ACM CCS, WWW, SIGKDD) và tải bộ template `acmart` chính thức; kiểm tra page limit và deadline.
2. **Chốt toàn bộ 9 điểm mở** trong `implementation/audits/implementation_gaps.md` (đặc biệt: nơi đặt Gap study, multiplicity cho Table 1, family cho Table 2).
3. **Nộp hồ sơ Ethics / IRB** cho nghiên cứu 720 readability ratings và chuẩn bị form consent.
4. **Cấp quyền & pin model/API:** tải `Qwen2.5-0.5B` và `Qwen2.5-1.5B`, lấy commit hash; chốt serving ID của `Val GPT-4o-mini`.

### Tuần 2: Hoàn thiện Dữ liệu & Tích hợp Baselines
1. **Soạn thảo Owner Corpus** (`pairs.jsonl`: 64 cặp/họ $\times$ 4 họ, cân bằng EN/VI, 3 prompts + aliases, neutral fact) + **256 passive held-out originals** + **neutral owner text**.
2. **Tải & lọc Dolma filler slice** (~100M tokens/arm, quét trùng lặp/canary strings).
3. **Xây dựng bộ bằng chứng cố định** cho adaptive fact-check.
4. **Cập nhật Code:**
   - Thay verbatim prompts LaunderBench vào `methods/launder.TRANSFORMS`.
   - Hoàn thiện tích hợp 4 external baselines (`LCS`, `Wei`, `STAMP`, `Cui`) trong `baselines/external_wrappers.py`.
   - Chạy `pytest -q`, `ruff check .`, `mypy src` đảm bảo xanh 100%.

### Tuần 3: Pilot Run & Kiểm định Calibration
1. **Chạy Pilot (`1 arm`, `1 seed` trên GPU):** đo thời gian thực tế (`elapsed_seconds`) và VRAM (`peak_allocated_bytes`) trong `training_run.json`.
2. **Kiểm tra Null Calibration** trên arm *filler-only* (đảm bảo FPR $\le 1\%$) và kiểm tra format trả lời của base model.
3. **Khóa tham số trên Pilot:** chốt ngưỡng dedup, `max_repeats`, và các prompt rewrite.
4. **Chốt kế hoạch thuê cụm GPU** dựa trên throughput đo được ở Pilot.

### Tuần 4–5: Chạy Thực nghiệm Chính (GPU Cluster) & Human Studies
1. **Chạy pipeline `--stage prepare`** để random hóa release và xuất `rewrite_requests.jsonl`.
2. **Chạy job rewrite offline (Val GPT-4o-mini)** để sinh `rewrite_responses.jsonl` (lưu ý chạy 2 pass cho VI–EN–VI và adaptive fact-check).
3. **Chạy song song các training & evaluation runs trên cụm GPU** (ưu tiên theo thứ tự: `RQ1` $\rightarrow$ `Adaptive` $\rightarrow$ `Baselines` $\rightarrow$ `RQ2/Ablations` $\rightarrow$ `Gap/Sensitivity`).
4. **Song song thực hiện đánh giá con người:**
   - 2 annotator song ngữ chấm *text-stage retention* ($S$) và adjudicate.
   - Thu thập 720 *readability ratings* và chạy `configs/rq3.yaml`.

### Tuần 6: Phân tích Dữ liệu & Chuyển đổi Bản thảo sang ACM (`acmart`)
1. **Export kết quả thật:** chạy `scripts/export_for_paper.py --input outputs/real_* --paper-dir ../paper`.
2. **Cập nhật bài viết:**
   - Điền và phân tích kết quả thật cho Table 1, Table 2, `Fig. rq1–rq3`, Gap study, RQ1–RQ3.
   - Cập nhật Abstract, Introduction, Discussion và Limitations theo đúng kết quả đo được (đặc biệt phần *adaptive filtering* để bảo vệ tính mới trước Cui et al.).
3. **Chuyển đổi LaTeX sang `acmart`:**
   - Chuyển `paper/main.tex` sang `\documentclass[sigconf,anonymous,review]{acmart}`.
   - Thêm CCS Concepts, Keywords; điều chỉnh layout bảng/hình cho vừa chuẩn trang ACM.

### Tuần 7: Kiểm tra Cuối, Mock Review & Nộp bài
1. **Kiểm tra Citation:** cập nhật trạng thái công khai của 2 bài ẩn danh ICLR 2027 và các preprint (`citation_todo.md`).
2. **Kiểm tra Ẩn danh & Biên dịch:** rà soát metadata PDF, đường dẫn local, tên tác giả; biên dịch sạch không lỗi/overfull.
3. **Mock Review & Đóng gói Artifact:** tự rà soát theo tiêu chuẩn phản biện ACM A* (Threat Model, Evaluation Rigor, Ethics, Reproducibility) và chuẩn bị gói code ẩn danh nếu có Artifact Evaluation.

---

## 3. Tóm tắt Những việc BẠN cần trực tiếp thực hiện ngay
Nếu muốn bắt đầu ngay hôm nay, đây là **5 đầu việc bạn cần tự tay xử lý** (vì liên quan đến quyết định nghiên cứu, dữ liệu thủ công, tài khoản/chi phí và quyền IRB):
1. **Chọn 1 hội nghị ACM A\* cụ thể** (CCS / WWW / SIGKDD / FAccT) và chốt **9 author decisions** trong `implementation_gaps.md`.
2. **Soạn thảo bộ Owner Corpus** (256 cặp EN/VI + 256 held-out originals) và **tải/lọc Dolma filler**.
3. **Xin xác nhận IRB / Ethics** cho nghiên cứu 720 lượt đọc của con người và tuyển 2 annotator song ngữ.
4. **Cấp quyền & chi phí:** chuẩn bị API key cho **Val GPT-4o-mini** (rewrite offline) và ngân sách thuê **GPU Ampere+ (24GB & 40–48GB)** trên EC2/cloud.
5. **Chạy 1 Pilot Run** để đo tốc độ GPU thật trước khi bấm nút chạy toàn bộ 54+ runs.
