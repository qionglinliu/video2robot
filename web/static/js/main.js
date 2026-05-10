/**
 * video2robot intranet workstation frontend
 */

const BASE_PROMPT = `Full-body shot of a single adult humanoid subject, with the entire body visible from head to feet at all times.

The subject is wearing tight-fitting motion capture style clothing: a short-sleeve shirt and slim athletic pants.
No coat, no jacket, no robe, no cloak, no skirt, no loose clothing, no accessories.

Static camera, eye-level, neutral perspective.
The subject remains fully inside the frame throughout the entire video.

The scene takes place in a realistic indoor room environment.
The room has clearly visible walls, floor, and corners.
The boundary between the floor and the walls is clearly visible.
The floor plane is clearly defined and fully visible.

Motion is biomechanically accurate and physically realistic.
Natural human joint limits, correct center-of-mass movement, realistic balance, gravity, inertia, and ground contact.
No camera movement, no cuts, no slow motion, no motion blur.`;

let currentProject = null;
let activeTasks = [];
let pollInterval = null;
let activeViserProject = null;
let viserStarting = false;
let viserFrameToken = null;
let projectNeedsRefresh = false;

const projectList = document.getElementById('project-list');
const taskContent = document.getElementById('task-content');
const detailTitle = document.getElementById('detail-title');
const detailContent = document.getElementById('detail-content');
const detailActions = document.getElementById('detail-actions');
const detailBadges = document.getElementById('detail-badges');
const downloadContent = document.getElementById('download-content');
const queuePill = document.getElementById('queue-pill');
const visualization = document.getElementById('visualization');
const viserFrame = document.getElementById('viser-frame');
const viserLoading = document.getElementById('viser-loading');
const uploadMeter = document.getElementById('upload-meter');
const uploadMeterFill = document.getElementById('upload-meter-fill');

async function api(method, path, body = null) {
    const options = { method, headers: { 'Content-Type': 'application/json' } };
    if (body) options.body = JSON.stringify(body);
    const res = await fetch(`/api${path}`, options);
    if (res.status === 401) {
        window.location.href = '/login';
        throw new Error('Authentication required');
    }
    if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `API error: ${res.status}`);
    }
    return res.json();
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text || '';
    return div.innerHTML;
}

function formatTime(seconds) {
    if (!seconds) return '';
    if (seconds < 60) return `${seconds}s`;
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return secs ? `${mins}m ${secs}s` : `${mins}m`;
}

function badge(label, cls = 'badge-pending') {
    return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

function taskLabel(type) {
    return {
        generate_video: '视频生成',
        extract_pose: '姿态提取',
        retarget: '机器人重定向',
    }[type] || type;
}

function taskStatusClass(status) {
    return {
        pending: 'badge-pending',
        running: 'badge-running',
        completed: 'badge-success',
        failed: 'badge-error',
    }[status] || 'badge-pending';
}

async function loadProviders() {
    const modelSelect = document.getElementById('input-model');
    const providerHint = document.getElementById('provider-hint');
    try {
        const result = await api('GET', '/pipeline/providers');
        modelSelect.innerHTML = result.models.map((model) => {
            const enabled = model.enabled !== false;
            const disabled = enabled ? '' : 'disabled';
            return `<option value="${model.value}" ${disabled}>${escapeHtml(model.label)}</option>`;
        }).join('');
        providerHint.textContent = result.ark_configured
            ? 'Seedance 适配器已预留，等待接入官方 API。'
            : 'Seedance 暂未启用，需要配置 ARK_API_KEY 并接入官方 API。';
    } catch (e) {
        modelSelect.innerHTML = '<option value="veo-3.1-fast">Veo 3.1 Fast</option>';
        providerHint.textContent = e.message;
    }
}

async function loadProjects() {
    try {
        const projects = await api('GET', '/projects');
        renderProjectList(projects);
    } catch (e) {
        projectList.innerHTML = `<div class="empty-state">${escapeHtml(e.message)}</div>`;
    }
}

function renderProjectList(projects) {
    if (!projects.length) {
        projectList.innerHTML = '<div class="empty-state">还没有项目。</div>';
        return;
    }

    projectList.innerHTML = projects.map((p) => {
        const statusText = [
            p.has_video ? 'video' : null,
            p.has_pose ? 'pose' : null,
            p.has_robot ? 'robot' : null,
        ].filter(Boolean).join(' / ') || '空项目';
        return `
        <article class="project-item ${currentProject === p.name ? 'selected' : ''}" data-name="${escapeHtml(p.name)}">
            <div class="project-title-row">
                <div>
                    <span class="project-name">${escapeHtml(p.name)}</span>
                    <div class="project-subtitle">${escapeHtml(statusText)}</div>
                </div>
                <span class="badge-row">
                    ${p.has_video ? badge('视频', 'badge-success') : badge('视频')}
                    ${p.has_pose ? badge('姿态', 'badge-success') : badge('姿态')}
                    ${p.has_robot ? badge(p.robot_type || '机器人', 'badge-success') : ''}
                </span>
            </div>
            ${p.prompt ? `<p class="project-prompt">${escapeHtml(p.prompt)}</p>` : ''}
        </article>
    `;
    }).join('');

    projectList.querySelectorAll('.project-item').forEach((item) => {
        item.addEventListener('click', () => selectProject(item.dataset.name));
    });
}

async function selectProject(name) {
    currentProject = name;
    document.querySelectorAll('.project-item').forEach((item) => {
        item.classList.toggle('selected', item.dataset.name === name);
    });

    try {
        const detail = await api('GET', `/projects/${name}`);
        renderProjectDetail(detail);
        await loadFileList(name);
    } catch (e) {
        detailContent.innerHTML = `<div class="empty-state">${escapeHtml(e.message)}</div>`;
    }
}

function renderProjectDetail(detail) {
    detailTitle.textContent = detail.name;
    detailActions.classList.remove('hidden');
    document.getElementById('btn-extract-pose').disabled = !detail.has_video;
    document.getElementById('btn-retarget').disabled = !detail.has_pose;
    document.getElementById('btn-export-csv').disabled = !detail.has_robot;
    document.getElementById('btn-visualize').disabled = !detail.has_robot;

    detailBadges.innerHTML = `
        ${detail.has_video ? badge('视频', 'badge-success') : badge('视频')}
        ${detail.has_pose ? badge('姿态', 'badge-success') : badge('姿态')}
        ${detail.has_robot ? badge(detail.robot_type || '机器人', 'badge-success') : ''}
    `;

    const video = detail.has_video
        ? `<video controls class="video-preview"><source src="/api/files/video/${detail.name}" type="video/mp4"></video>`
        : '<div class="empty-state">还没有上传视频。</div>';

    detailContent.innerHTML = `
        <div class="detail-grid">
            <div class="preview-card">
                ${video}
                ${detail.prompt ? `<p class="project-prompt">${escapeHtml(detail.prompt)}</p>` : ''}
            </div>
            <aside class="meta-box">
                <p class="eyebrow">概览</p>
                <dl>
                    <div><dt>视频大小</dt><dd>${detail.video_size_mb ? `${detail.video_size_mb.toFixed(2)} MB` : '-'}</dd></div>
                    <div><dt>轨迹数量</dt><dd>${detail.num_tracks || 0}</dd></div>
                    <div><dt>机器人</dt><dd>${escapeHtml(detail.robot_type || '未重定向')}</dd></div>
                    <div><dt>创建时间</dt><dd>${detail.created_at ? escapeHtml(detail.created_at.slice(0, 19)) : '-'}</dd></div>
                </dl>
            </aside>
        </div>
    `;
}

async function loadFileList(project) {
    if (!project) return;
    try {
        const result = await api('GET', `/files/list/${project}`);
        renderDownloads(result);
    } catch (e) {
        downloadContent.innerHTML = `<div class="empty-state">${escapeHtml(e.message)}</div>`;
    }
}

function renderDownloads(result) {
    const hasRobotMotion = result.files.some((file) => file.kind === 'robot_motion');
    const csvAction = result.has_csv_zip
        ? `<a class="download-link" href="/api/files/download/${result.project}/robot_motion_csv.zip">下载 CSV</a>`
        : hasRobotMotion
            ? '<button id="download-export-csv" class="secondary-button">导出 CSV</button>'
            : '<span class="download-meta">请先重定向</span>';

    const rows = result.files.map((file) => `
        <div class="download-row">
            <div>
                <div class="download-name">${escapeHtml(file.name)}</div>
                <div class="download-meta">${escapeHtml(fileKindLabel(file.kind))} · ${file.size_mb} MB</div>
            </div>
            <a class="download-link" href="${file.download_url}">下载</a>
        </div>
    `).join('');

    downloadContent.innerHTML = `
        <div class="download-list">
            ${rows || '<div class="empty-state">还没有可下载的输出文件。</div>'}
            <div class="download-row csv-row">
                <div>
                    <div class="download-name">CSV 文件包</div>
                    <div class="download-meta">${result.csv_count || 0} 个 CSV 文件</div>
                </div>
                ${csvAction}
            </div>
        </div>
    `;

    const exportBtn = document.getElementById('download-export-csv');
    if (exportBtn) exportBtn.addEventListener('click', exportCsv);
}

function fileKindLabel(kind) {
    return {
        video: '视频',
        scene: '3D 场景',
        meshcapade: 'Meshcapade',
        csv_zip: 'CSV 压缩包',
        robot_motion: '机器人动作',
        file: '文件',
    }[kind] || kind;
}

async function uploadFile(projectName, file) {
    return new Promise((resolve, reject) => {
        const formData = new FormData();
        formData.append('file', file);
        const xhr = new XMLHttpRequest();
        xhr.open('POST', `/api/files/upload/${projectName}`);
        xhr.upload.onprogress = (event) => {
            if (!event.lengthComputable) return;
            const percent = Math.round((event.loaded / event.total) * 100);
            uploadMeter.classList.remove('hidden');
            uploadMeterFill.style.width = `${percent}%`;
        };
        xhr.onload = () => {
            if (xhr.status >= 200 && xhr.status < 300) {
                resolve(JSON.parse(xhr.responseText || '{}'));
            } else if (xhr.status === 401) {
                window.location.href = '/login';
                reject(new Error('需要重新登录'));
            } else {
                reject(new Error(xhr.responseText || '上传失败'));
            }
        };
        xhr.onerror = () => reject(new Error('上传失败'));
        xhr.send(formData);
    });
}

function enqueueLocalTask(task, extras = {}) {
    const merged = { ...task, ...extras, _handled: false };
    activeTasks.push(merged);
    startPolling();
    return merged;
}

async function pollTrackedTasks() {
    for (let i = activeTasks.length - 1; i >= 0; i--) {
        const local = activeTasks[i];
        try {
            const updated = await api('GET', `/pipeline/tasks/${local.id}`);
            Object.assign(local, updated);
            if (updated.status === 'completed' && !local._handled) {
                local._handled = true;
                projectNeedsRefresh = true;
                if (local.nextStep === 'pose') {
                    const next = await api('POST', '/pipeline/extract-pose', {
                        project: local.project,
                        static_camera: local.staticCamera || false,
                    });
                    enqueueLocalTask(next, { nextStep: 'robot', robot: local.robot, staticCamera: local.staticCamera });
                } else if (local.nextStep === 'robot') {
                    const next = await api('POST', '/pipeline/retarget', {
                        project: local.project,
                        robot_type: local.robot || 'unitree_g1',
                        all_tracks: true,
                    });
                    enqueueLocalTask(next);
                }
            }
            if (['completed', 'failed'].includes(updated.status) && local._handled !== false) {
                activeTasks.splice(i, 1);
            } else if (updated.status === 'failed') {
                projectNeedsRefresh = true;
                activeTasks.splice(i, 1);
            }
        } catch (e) {
            console.error(e);
        }
    }
}

async function loadQueue() {
    try {
        const queue = await api('GET', '/queue');
        renderQueue(queue);
    } catch (e) {
        taskContent.innerHTML = `<div class="empty-state">${escapeHtml(e.message)}</div>`;
    }
}

function renderQueue(queue) {
    const pieces = [];
    if (queue.running) pieces.push(renderTask(queue.running, '运行中'));
    for (const task of queue.waiting) pieces.push(renderTask(task, `排队 #${task.queue_position || '-'}`));
    if (!pieces.length) {
        taskContent.innerHTML = '<div class="empty-state">当前没有运行中的任务。</div>';
        queuePill.textContent = '队列空闲';
        queuePill.classList.remove('running');
        return;
    }
    taskContent.innerHTML = pieces.join('');
    queuePill.textContent = queue.running
        ? `运行中 · ${queue.waiting_count} 个等待`
        : `${queue.waiting_count} 个等待`;
    queuePill.classList.add('running');
}

function renderTask(task, label) {
    const percent = Math.round((task.progress || 0) * 100);
    const stage = task.stage_name || task.message || label;
    const elapsed = formatTime(task.elapsed_seconds);
    return `
        <div class="task-item">
            <div class="task-top">
                <div>
                    <div class="task-name">${taskLabel(task.type)}</div>
                    <div class="task-meta">${escapeHtml(task.project)} · ${escapeHtml(stage)} ${elapsed ? `· ${elapsed}` : ''}</div>
                </div>
                ${badge(label, taskStatusClass(task.status))}
            </div>
            <div class="progress-bar"><div class="progress-bar-fill" style="width:${percent}%"></div></div>
            ${task.error ? `<p class="form-error">${escapeHtml(task.error)}</p>` : ''}
        </div>
    `;
}

async function pollAll() {
    await pollTrackedTasks();
    await loadQueue();
    await loadProjects();
    if (currentProject) {
        await loadFileList(currentProject);
        if (projectNeedsRefresh) {
            projectNeedsRefresh = false;
            await selectProject(currentProject);
        }
    }
}

function startPolling() {
    if (!pollInterval) {
        pollInterval = setInterval(pollAll, 2500);
    }
}

async function startPipeline() {
    const btn = document.getElementById('btn-start-pipeline');
    const mode = document.querySelector('input[name="input-mode"]:checked').value;
    const robot = document.getElementById('input-robot').value;
    const staticCamera = document.getElementById('toggle-static-camera').checked;

    btn.disabled = true;
    btn.textContent = '提交中...';
    uploadMeter.classList.add('hidden');
    uploadMeterFill.style.width = '0%';

    try {
        const project = await api('POST', '/projects', {});
        currentProject = project.name;

        if (mode === 'upload') {
            const fileInput = document.getElementById('input-video');
            if (!fileInput.files.length) throw new Error('请选择一个视频文件');
            await uploadFile(project.name, fileInput.files[0]);
            const task = await api('POST', '/pipeline/extract-pose', {
                project: project.name,
                static_camera: staticCamera,
            });
            enqueueLocalTask(task, { nextStep: 'robot', robot, staticCamera });
        } else {
            const action = document.getElementById('input-action').value.trim();
            const model = document.getElementById('input-model').value;
            const duration = parseInt(document.getElementById('input-duration').value, 10);
            if (!action) throw new Error('请输入动作描述');

            const body = { project: project.name, model, duration };
            if (document.getElementById('toggle-base-prompt').checked) {
                body.action = action;
            } else {
                body.raw_prompt = action;
            }
            const task = await api('POST', '/pipeline/generate-video', body);
            enqueueLocalTask(task, { nextStep: 'pose', robot, staticCamera });
        }

        await loadProjects();
        await selectProject(project.name);
        await loadQueue();
    } catch (e) {
        alert(`错误：${e.message}`);
    } finally {
        btn.disabled = false;
        btn.textContent = '提交任务';
    }
}

async function exportCsv() {
    if (!currentProject) return;
    const buttons = [document.getElementById('btn-export-csv'), document.getElementById('download-export-csv')].filter(Boolean);
    buttons.forEach((btn) => {
        btn.disabled = true;
        btn.textContent = '导出中...';
    });
    try {
        const result = await api('POST', `/files/export-csv/${currentProject}`);
        await loadFileList(currentProject);
        if (result.download_url) window.location.href = result.download_url;
    } catch (e) {
        alert(`错误：${e.message}`);
    } finally {
        buttons.forEach((btn) => {
            btn.disabled = false;
            btn.textContent = '导出 CSV';
        });
    }
}

async function openVisualization(project) {
    if (!project || viserStarting) return;
    viserStarting = true;
    const btn = document.getElementById('btn-visualize');
    btn.disabled = true;
    btn.textContent = '启动中...';
    visualization.classList.remove('hidden');
    showViserLoading('正在启动可视化服务...');
    try {
        const result = await api('POST', '/viser/start', { project, all_tracks: true });
        const session = result.session || {};
        activeViserProject = session.project || project;
        setViserFrameSource(session.url);
    } catch (e) {
        showViserLoading(e.message, true);
    } finally {
        btn.disabled = false;
        btn.textContent = '可视化';
        viserStarting = false;
    }
}

async function stopCurrentVisualization() {
    const project = activeViserProject;
    if (project) await api('POST', '/viser/stop', { project }).catch(() => {});
    activeViserProject = null;
    viserFrameToken = null;
    viserFrame.src = 'about:blank';
    visualization.classList.add('hidden');
}

function showViserLoading(message, isError = false) {
    viserLoading.classList.remove('hidden');
    viserLoading.textContent = message;
    viserLoading.style.color = isError ? 'var(--danger)' : 'var(--muted)';
}

function setViserFrameSource(url) {
    if (!url) {
        showViserLoading('无法获取可视化地址', true);
        return;
    }
    const host = window.location.hostname || 'localhost';
    let safeUrl = url.replace('://0.0.0.0', `://${host}`);
    if (host !== '127.0.0.1' && host !== 'localhost') {
        safeUrl = safeUrl.replace('://127.0.0.1', `://${host}`).replace('://localhost', `://${host}`);
    }
    viserFrameToken = safeUrl;
    showViserLoading('正在连接可视化服务...');
    viserFrame.src = safeUrl;
}

viserFrame.addEventListener('load', () => {
    if (viserFrameToken) viserLoading.classList.add('hidden');
});

document.querySelectorAll('input[name="input-mode"]').forEach((radio) => {
    radio.addEventListener('change', (event) => {
        const upload = event.target.value === 'upload';
        document.getElementById('upload-section').classList.toggle('hidden', !upload);
        document.getElementById('prompt-section').classList.toggle('hidden', upload);
    });
});

document.getElementById('toggle-base-prompt').addEventListener('change', (event) => {
    document.getElementById('base-prompt-text').classList.toggle('hidden', !event.target.checked);
});

document.getElementById('btn-start-pipeline').addEventListener('click', startPipeline);
document.getElementById('btn-refresh-projects').addEventListener('click', loadProjects);
document.getElementById('btn-extract-pose').addEventListener('click', async () => {
    if (!currentProject) return;
    const task = await api('POST', '/pipeline/extract-pose', {
        project: currentProject,
        static_camera: document.getElementById('toggle-static-camera').checked,
    });
    enqueueLocalTask(task);
    await loadQueue();
});
document.getElementById('btn-retarget').addEventListener('click', async () => {
    if (!currentProject) return;
    const task = await api('POST', '/pipeline/retarget', { project: currentProject, all_tracks: true });
    enqueueLocalTask(task);
    await loadQueue();
});
document.getElementById('btn-export-csv').addEventListener('click', exportCsv);
document.getElementById('btn-visualize').addEventListener('click', () => openVisualization(currentProject));
document.getElementById('btn-close-viser').addEventListener('click', stopCurrentVisualization);
document.getElementById('btn-logout').addEventListener('click', async () => {
    await api('POST', '/auth/logout').catch(() => {});
    window.location.href = '/login';
});

document.getElementById('base-prompt-text').value = BASE_PROMPT;

loadProviders();
loadProjects();
loadQueue();
startPolling();
