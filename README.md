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

PromptHMR / GMR 运行依赖一组模型文件，尤其是：

- SMPL-X:
  - `third_party/PromptHMR/data/body_models/smplx/SMPLX_NEUTRAL.npz`
- SMPL:
  - `third_party/PromptHMR/data/body_models/smpl/SMPL_NEUTRAL.pkl`
  - `third_party/PromptHMR/data/body_models/smpl/SMPL_FEMALE.pkl`
  - `third_party/PromptHMR/data/body_models/smpl/SMPL_MALE.pkl`
- PromptHMR checkpoints:
  - `.../data/pretrain/phmr/checkpoint.ckpt`
  - `.../data/pretrain/phmr/config.yaml`
  - `.../data/pretrain/phmr_vid/prhmr_release_002.ckpt`
  - `.../data/pretrain/phmr_vid/prhmr_release_002.yaml`
- 其它关键权重：
  - `.../data/pretrain/sam2_ckpts/sam2_hiera_tiny.pt`
  - `.../data/pretrain/sam2_ckpts/keypoint_rcnn_5ad38f.pkl`
  - `.../data/pretrain/vitpose-h-coco_25.pth`
  - `.../data/body_models/smplx2smpl_joints.npy`

### 5.1 官方脚本下载（优先）

```bash
cd third_party/PromptHMR
conda run -n phmr_pt2.6 bash scripts/fetch_smplx.sh
conda run -n phmr_pt2.6 bash scripts/fetch_data.sh
```

### 5.2 如果 Google Drive 限流

可手工下载并拷贝到对应目录（常见于 `Too many users`）。

---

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

## 12. License

本仓库代码受第三方依赖许可证影响：

- GMR: MIT
- PromptHMR: 非商业科研用途限制（请务必阅读其许可证）

---

## 13. 致谢

- PromptHMR
- GMR
- 及相关开源社区贡献者
