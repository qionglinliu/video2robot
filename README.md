# video2robot

Video / Prompt -> Human Pose (SMPL-X) -> Robot Motion 的端到端流水线。

本项目支持两种使用方式：

1. **CLI**：命令行一键跑完整流程。
2. **Web UI**：局域网内上传视频、排队处理、3D 可视化、导出 CSV/ZIP。

---

## 效果预览

![内网处理工作台](docs/images/workstation.svg)

![处理流程](docs/images/pipeline.svg)

![输出文件](docs/images/outputs.svg)

---

## 1. 功能概览

- 输入：
  - 文本动作描述（可走 Veo/Sora 生成视频）
  - 或直接上传 / 指定本地视频
- 中间过程：
  - PromptHMR 提取多人姿态与世界坐标（`results.pkl`）
  - 自动导出 `smplx.npz` + `smplx_track_*.npz`
- 输出：
  - `robot_motion*.pkl`
  - `robot_motion*_twist.pkl`
  - Web 一键导出 `robot_motion_csv.zip`（CSV）
- 可视化：
  - Web 内置 video + 3D robot 同步播放（viser）

---

## 2. 系统要求

- OS：推荐 Ubuntu 20.04 / 22.04
- GPU：NVIDIA（建议 24GB 显存级别，如 4090）
- Python / Conda：
  - `gmr` 环境：Python 3.10
  - `phmr_pt2.6` 环境：Python 3.12（PromptHMR 官方 2.6 路线）
- 其他：
  - `ffmpeg` / `ffprobe`
  - 不需要 ROS

---

## 3. 项目结构（核心）

```text
video2robot/
├── scripts/
│   ├── run_pipeline.py
│   ├── extract_pose.py
│   ├── convert_to_robot.py
│   └── pkl_to_jsonl.py
├── video2robot/
│   ├── pose/
│   ├── robot/
│   ├── video/
│   └── visualization/
├── web/
│   ├── app.py
│   ├── routers/
│   ├── static/
│   └── templates/
└── third_party/
    ├── PromptHMR
    └── GMR
```

---

## 4. 安装步骤（推荐实战流程）

> 以下流程是按本仓库实测可跑通路径整理。

### 4.1 拉代码与子模块

```bash
git clone https://github.com/qionglinliu/video2robot.git
cd video2robot
git submodule update --init --recursive
```

### 4.2 创建环境

```bash
conda create -n gmr python=3.10 -y
conda create -n phmr_pt2.6 python=3.12 -y
```

### 4.3 安装 GMR 侧依赖

```bash
conda run -n gmr python -m pip install -U pip
conda run -n gmr python -m pip install -e .
conda run -n gmr python -m pip install -e third_party/GMR
```

如果重定向阶段遇到 `betas / expression` 维度不匹配，可以把本仓库提供的兼容补丁应用到 GMR 子模块：

```bash
git -C third_party/GMR apply ../../patches/gmr-smplx-dim-compat.patch
```

### 4.4 安装 PromptHMR 侧依赖

```bash
conda run -n phmr_pt2.6 python -m pip install -U pip
cd third_party/PromptHMR
bash scripts/install.sh --pt_version=2.6 --world-video=true
cd ../../
conda run -n phmr_pt2.6 python -m pip install -r requirements.txt
```

---

## 5. 模型与数据准备（重点）

PromptHMR / GMR 运行依赖一组模型、权重和预编译 wheel。官方脚本优先，Google Drive 限流时可以按下面的表格手动下载。

下面表格中的 `data/...` 路径均相对于 `third_party/PromptHMR/`。

### 5.1 官方脚本下载（优先）

```bash
cd third_party/PromptHMR
conda run -n phmr_pt2.6 bash scripts/fetch_smplx.sh
conda run -n phmr_pt2.6 bash scripts/fetch_data.sh
```

`fetch_smplx.sh` 会要求你登录 SMPL / SMPL-X 官网账号；这些人体模型文件不是公开 Google Drive 文件，需要按官方许可下载。

### 5.2 SMPL / SMPL-X 人体模型

| 目标路径 | 下载入口 | 说明 |
| --- | --- | --- |
| `data/body_models/smplx/SMPLX_NEUTRAL.npz` | [SMPL-X 官网](https://smpl-x.is.tue.mpg.de) / [PromptHMR slim neutral Google Drive](https://drive.google.com/file/d/1v9Qy7ZXWcTM8_a9K2nSLyyVrJMFYcUOk/view?usp=sharing) | PromptHMR 会读取这个文件名；本仓库实测可用 `SMPLX_neutral_array_f32_slim.npz` 并软链接为 `SMPLX_NEUTRAL.npz`。 |
| `data/body_models/smpl/SMPL_NEUTRAL.pkl` | [SMPL 官网](https://smpl.is.tue.mpg.de) | 下载 `SMPL_python_v.1.1.0.zip` 后由脚本重命名得到。 |
| `data/body_models/smpl/SMPL_FEMALE.pkl` | [SMPL 官网](https://smpl.is.tue.mpg.de) | 同上。 |
| `data/body_models/smpl/SMPL_MALE.pkl` | [SMPL 官网](https://smpl.is.tue.mpg.de) | 同上。 |
| `data/body_models/J_regressor_h36m.npy` | [Google Drive](https://drive.google.com/file/d/1gfJohwV63O9cvCo9oHWtQgilEqoBBsg1/view?usp=sharing) | PromptHMR supplementary body model file。 |
| `data/body_models/smpl_mean_params.npz` | [Google Drive](https://drive.google.com/file/d/1O1--UkEFxCH8IwsYecdFuhjSVH0LlA7x/view?usp=sharing) | PromptHMR supplementary body model file。 |
| `data/body_models/smplx2smpl_joints.npy` | [Google Drive](https://drive.google.com/file/d/14wB62zX-OMF98xQegYsKEEi84W8gA9D0/view?usp=sharing) | SMPL-X 到 SMPL joints 转换所需。 |
| `data/body_models/smplx2smpl.pkl` | [Google Drive](https://drive.google.com/file/d/1B9LtDH_mMWJZn5P2QnG_3PeQtHSIKOPg/view?usp=sharing) | SMPL-X 到 SMPL mesh 转换所需。 |
| Supplementary folder | [Google Drive folder](https://drive.google.com/drive/folders/1JU7CuU2rKkwD7WWjvSZJKpQFFk_Z6NL7?usp=share_link) | 上面 4 个 supplementary 文件的文件夹入口。 |

如果你下载到的文件名是 `SMPLX_neutral_array_f32_slim.npz`，可以这样建立兼容文件名：

```bash
cd third_party/PromptHMR
mkdir -p data/body_models/smplx
ln -sf SMPLX_neutral_array_f32_slim.npz data/body_models/smplx/SMPLX_NEUTRAL.npz
```

### 5.3 PromptHMR 权重

| 目标路径 | Google Drive | 说明 |
| --- | --- | --- |
| `data/pretrain/phmr/checkpoint.ckpt` | [Google Drive](https://drive.google.com/file/d/1uQwMCkkqtyQIwuBeWwE83XcOlISKbTHB/view?usp=sharing) | PromptHMR base checkpoint。 |
| `data/pretrain/phmr/config.yaml` | [Google Drive](https://drive.google.com/file/d/1P3EEmBDeRRORhBkUhwPZclZxd7U3Z-yo/view?usp=sharing) | PromptHMR base config。 |
| `data/pretrain/phmr_vid/prhmr_release_002.ckpt` | [Google Drive](https://drive.google.com/file/d/1ArARc4hMpxSSZc0r6JIpXPFkzR6c8uEB/view?usp=sharing) | PromptHMR video checkpoint。 |
| `data/pretrain/phmr_vid/prhmr_release_002.yaml` | [Google Drive](https://drive.google.com/file/d/1t282bZ_VmTSmB4GnivJRyVhLIsvhyscx/view?usp=sharing) | PromptHMR video config。 |
| PromptHMR base folder | [Google Drive folder](https://drive.google.com/drive/folders/1EQ7arZz135T-WpxkS_K1R_hjZp3prh-y?usp=share_link) | `checkpoint.ckpt` + `config.yaml`。 |
| PromptHMR video folder | [Google Drive folder](https://drive.google.com/drive/folders/18SywG7Fc_iTfVNaikjHAZmy-A9I85eKv?usp=sharing) | `prhmr_release_002.*`。 |
| BEDLAM2 optional checkpoints | [Google Drive folder](https://drive.google.com/drive/folders/1V2q1lWTba5hOcT-bEDTv6Cxx3fbltJyg?usp=sharing) | PromptHMR 官方可选 BEDLAM2 权重；默认流程不强制需要。 |

### 5.4 检测、分割、相机、关键点权重

| 目标路径 | 下载链接 | 说明 |
| --- | --- | --- |
| `data/pretrain/sam2_ckpts/keypoint_rcnn_5ad38f.pkl` | [Google Drive](https://drive.google.com/file/d/1KyOwvTE51wel2t-eKnBKdUGju_jHaMpN/view?usp=sharing) | Detectron2 keypoint R-CNN 权重。 |
| `data/pretrain/sam2_ckpts/sam2_hiera_tiny.pt` | [Google Drive](https://drive.google.com/file/d/1WndLgBhxrB3JIo9Zp2hZqqEUEedJ8VSe/view?usp=sharing) | SAM2 tiny checkpoint。 |
| `data/pretrain/keypoint_rcnn_5ad38f.pkl` | [Google Drive](https://drive.google.com/file/d/1KyOwvTE51wel2t-eKnBKdUGju_jHaMpN/view?usp=sharing) | 兼容旧路径；通常可与 `sam2_ckpts/` 下文件相同。 |
| `data/pretrain/camcalib_sa_biased_l2.ckpt` | [Google Drive](https://drive.google.com/file/d/1t4tO0OM5s8XDvAzPW-5HaOkQuV3dHBdO/view?usp=sharing) | Camera calibration checkpoint。 |
| `data/pretrain/droidcalib.pth` | [Google Drive](https://drive.google.com/file/d/14hgb59Jk2Pvfiqy4nntE7dUrcKgFmKSj/view?usp=sharing) | DROID calibration checkpoint。 |
| `data/pretrain/vitpose-h-coco_25.pth` | [Google Drive](https://drive.google.com/file/d/1ZprPoNXe_f9a9flr0RhS3XCJBfqhFSeE/view?usp=sharing) | ViTPose H COCO 25 checkpoint。 |
| `data/pretrain/sam_vit_h_4b8939.pth` | [Meta official URL](https://dl.fbaipublicfiles.com/segment_anything/sam_vit_h_4b8939.pth) | SAM ViT-H checkpoint；官方脚本用 Meta 直链，不是 Google Drive。 |
| Third-party checkpoints folder | [Google Drive folder](https://drive.google.com/drive/folders/1OKhTdL1QVFH3f4hbIEa7jLANx4azuPi1?usp=sharing) | `keypoint_rcnn_5ad38f.pkl` + `sam2_hiera_tiny.pt`。 |

### 5.5 PromptHMR 预编译 wheels（world-video 必需）

如果执行 `bash scripts/install.sh --pt_version=2.6 --world-video=true`，脚本会从下面的 Google Drive 文件夹下载 Python 3.12 / Torch 2.6 对应 wheel：

| 文件 | Google Drive |
| --- | --- |
| `data/wheels/detectron2-0.9-cp312-cp312-linux_x86_64.whl` | [Google Drive](https://drive.google.com/file/d/1dw0iRhrygTmJjdXIMfXoUg310L2BB29Z/view?usp=sharing) |
| `data/wheels/droid_backends_intr-0.4-cp312-cp312-linux_x86_64.whl` | [Google Drive](https://drive.google.com/file/d/1Chgk-vVC9EVo9L7h-TsOYlpTZ6RIZEiT/view?usp=sharing) |
| `data/wheels/gloss_rs-0.6.0-cp38-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl` | [Google Drive](https://drive.google.com/file/d/1Q6H1RmA7zakUTDcF5uSZnnIKr4DY8pq3/view?usp=sharing) |
| `data/wheels/gloss-0.5.0-cp38-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl` | [Google Drive](https://drive.google.com/file/d/1ufgMRHdFI70EXP_ooGg6h6wIjMR21rRU/view?usp=sharing) |
| `data/wheels/lietorch-0.4-cp312-cp312-linux_x86_64.whl` | [Google Drive](https://drive.google.com/file/d/1M7PJT6-00BRLuzcaJUflFT0mTHGdITEb/view?usp=sharing) |
| `data/wheels/sam2-1.6-cp312-cp312-linux_x86_64.whl` | [Google Drive](https://drive.google.com/file/d/1BaMz1U-mOIdr2gq04QKs7oGjEdNeqBen/view?usp=sharing) |
| Python 3.12 wheels folder | [Google Drive folder](https://drive.google.com/drive/folders/151gPvMaUWok_pDQT6h8Rpvk_rCcKvcWZ?usp=sharing) |
| Python 3.11 / Torch 2.4 wheels folder | [Google Drive folder](https://drive.google.com/drive/folders/1IXyhVqL25ofI-tYqyUZCqF-h4V20795H?usp=sharing) |

### 5.6 可选数据

| 内容 | Google Drive | 说明 |
| --- | --- | --- |
| Evaluation annotations | [Google Drive folder](https://drive.google.com/drive/folders/1JKGXTDGaSpJ1Cp-_ikLMsw7MO7OyymIe?usp=share_link) | 仅评测需要，正常 Web/CLI 推理不强制。 |
| PromptHMR examples | [Google Drive folder](https://drive.google.com/drive/folders/1uhy_8rCjOELqR9G5BXBKu0-cnQOSHFkD?usp=sharing) | 官方示例视频。 |

### 5.7 如果 Google Drive 限流

常见报错是 `Too many users have viewed or downloaded this file recently`。处理方式：

1. 优先用浏览器打开上表里的单文件链接，手动下载到 `~/Downloads`。
2. 按“目标路径”拷贝到 `third_party/PromptHMR/data/...`。
3. 文件名必须和表格里的目标文件名一致。

## 6. 可选 API Key（仅文本生成视频时需要）

创建 `.env`：

```bash
cp .env.example .env
```

填写：

```bash
VIDEO2ROBOT_WEB_PASSWORD=你的内网访问密码
VIDEO2ROBOT_COOKIE_SECRET=一串随机字符
VIDEO2ROBOT_HOST=0.0.0.0
VIDEO2ROBOT_PORT=8000
VIDEO2ROBOT_PHMR_ENV=phmr_pt2.6
VIDEO2ROBOT_GMR_ENV=gmr
GOOGLE_API_KEY=...
OPENAI_API_KEY=...
ARK_API_KEY=
```

> 如果你只上传本地视频，`GOOGLE_API_KEY` / `OPENAI_API_KEY` / `ARK_API_KEY` 可以为空。`ARK_API_KEY` 目前是火山方舟 / Seedance 的预留配置入口。

---

## 7. 快速开始

### 7.1 CLI：从本地视频跑完整流程（推荐先验通）

```bash
conda run -n gmr python scripts/run_pipeline.py \
  --video /abs/path/to/video.mp4 \
  --name demo_001 \
  --phmr-env phmr_pt2.6 \
  --gmr-env gmr \
  --static-camera
```

### 7.2 CLI：仅执行机器人重定向（已有 smplx）

```bash
conda run -n gmr python scripts/convert_to_robot.py \
  --project data/demo_001 \
  --robot unitree_g1 \
  --all-tracks
```

---

## 8. Web UI 使用

### 8.1 本机启动

```bash
bash scripts/run_web.sh
```

打开：

`http://127.0.0.1:8000`

默认密码来自 `.env` 的 `VIDEO2ROBOT_WEB_PASSWORD`。如果没有配置，临时默认值是 `video2robot`，建议内网使用前改掉。

### 8.2 局域网访问

确认 `.env` 中：

```bash
VIDEO2ROBOT_HOST=0.0.0.0
VIDEO2ROBOT_PORT=8000
```

启动后，同一局域网其它电脑访问：

```text
http://你的机器IP:8000
```

### 8.3 systemd 常驻服务

```bash
sudo cp deploy/video2robot-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now video2robot-web
sudo systemctl status video2robot-web
```

日志：

```bash
journalctl -u video2robot-web -f
```

按钮说明：

- **提交任务**：上传视频或提交 Prompt，任务进入单 GPU 队列
- **提取姿态**：仅做人姿估计，生成 `smplx*.npz`
- **重定向**：将人体姿态转成机器人动作，生成 `robot_motion*.pkl`
- **可视化**：打开 video + robot 的 3D 同步预览
- **导出 CSV**：导出当前项目所有 `robot_motion*.pkl` 为 CSV，并自动下载 `robot_motion_csv.zip`

---

## 9. CSV 导出

### 9.1 Web 一键导出（推荐）

在项目页点击 `Export CSV`，浏览器会直接下载 zip。

### 9.2 CLI 导出（GMR 官方脚本）

```bash
conda run -n gmr python third_party/GMR/scripts/batch_gmr_pkl_to_csv.py \
  --folder data/demo_001
```

输出目录：

`data/demo_001/csv/*.csv`

常见 CSV 文件：

- `robot_motion.csv`：默认轨迹的完整机器人动作。
- `robot_motion_track_1.csv`：第 1 条人物轨迹的完整机器人动作。
- `robot_motion_twist.csv`：默认轨迹的 TWIST 控制格式，通常更适合 Unitree G1 / TWIST 接口。
- `robot_motion_track_1_twist.csv`：第 1 条人物轨迹的 TWIST 控制格式。

TWIST 版本保留 `root_pos`、`root_rot` 和 G1 常用的 23 个关节控制量；相对完整 CSV，它会省略 GMR 内部保留但 TWIST 控制接口通常不直接使用的冗余自由度或中间字段。

---

## 10. 主要输出文件

以 `data/demo_001/` 为例：

- `original.mp4`：输入视频
- `results.pkl`：PromptHMR 全量结果（可很大）
- `smplx.npz`：默认轨迹 SMPL-X
- `smplx_track_*.npz`：多轨迹 SMPL-X
- `smplx_tracks.json`：轨迹元信息
- `robot_motion.pkl`：默认轨迹机器人动作
- `robot_motion_track_*.pkl`：多轨迹机器人动作
- `robot_motion*_twist.pkl`：23 DoF TWIST 版本
- `csv/*.csv`：导出 CSV
- `world4d.mcs`, `world4d.glb`：世界坐标可视化文件

---

## 11. 常见问题（FAQ）

### Q1: `python: command not found`
用 `python3`，或直接用 `conda run -n <env> python ...`。

### Q2: `SMPLX_NEUTRAL.npz` / `SMPL_NEUTRAL.pkl` 缺失
模型未下载完整，重新执行 `fetch_smplx.sh`，或手动下载后放到 `data/body_models` 对应目录。

### Q3: `Too many users have viewed or downloaded this file recently`
Google Drive 限流，改为浏览器手动下载并拷贝到目标路径。

### Q4: Web 首页 `Internal Server Error`
通常是依赖版本与模板调用不匹配，更新到当前仓库版本即可（已修复兼容逻辑）。

### Q5: `GMR` 报维度不匹配（betas / expression）
当前仓库已加入自动维度对齐兼容，不需要手工改 `npz`。

---

## 12. License 许可

This project depends on third-party libraries with their own licenses.

该项目依赖于拥有自身许可的第三方库：

- **video2robot core code**: MIT License. See [`LICENSE`](LICENSE).
- **GMR**: MIT License. See [`third_party/GMR/LICENSE`](third_party/GMR/LICENSE).
- **PromptHMR**: Non-Commercial Scientific Research Use Only. See [`third_party/PromptHMR/LICENSE`](third_party/PromptHMR/LICENSE).

Please review all licenses before use.

请在使用前仔细阅读相关许可证。

> The core video2robot code is MIT-licensed, but using this repository end-to-end with PromptHMR inherits PromptHMR's **Non-Commercial Scientific Research Use Only** restriction. Commercial use requires obtaining appropriate permission from the PromptHMR authors.
>
> video2robot 的核心代码是 MIT 许可；但端到端使用本仓库时，如果包含 PromptHMR，则需要遵守 PromptHMR 的 **仅限非商业科学研究用途** 限制。商业用途需要获得 PromptHMR 作者的适当许可。

---

## 13. Acknowledgements 致谢

This project builds upon the following excellent open source projects:

该项目建立在以下优秀的开源项目基础上：

- [video2robot](https://github.com/qionglinliu/video2robot.git): this intranet workstation edition / 本项目当前维护仓库。
- [AIM-Intelligence/video2robot](https://github.com/AIM-Intelligence/video2robot): original video-to-robot project foundation / 原始 video2robot 项目基础。
- [PromptHMR](https://github.com/taeyoun811/PromptHMR): 3D human mesh recovery from video / 从视频中恢复 3D 人体网格。
- [GMR](https://github.com/taeyoun811/GMR): general motion retargeting framework / 通用运动重定向框架。
- [viser](https://github.com/nerfstudio-project/viser): interactive 3D visualization / 交互式 3D 可视化。
- Detectron2, SAM/SAM2, DROID-SLAM, Metric3D, ViTPose, SPEC and the related open-source communities.

Thanks to the authors and communities behind these projects.

感谢这些项目背后的作者与开源社区。
