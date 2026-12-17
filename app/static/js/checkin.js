const photoInput = document.getElementById("photo-input");
const choosePhotoButton = document.getElementById("choose-photo");
const submitButton = document.getElementById("submit");
const preview = document.getElementById("preview");
const placeholder = document.getElementById("placeholder");
const resultBox = document.getElementById("result");
const messageBox = document.getElementById("message");

let selectedFile = null;
let previewUrl = null;
let retryActive = false;
let retryTimer = null;

choosePhotoButton.addEventListener("click", () => {
    photoInput.value = "";
    photoInput.click();
});

photoInput.addEventListener("change", () => {
    const file = photoInput.files[0];
    if (!file) {
        return;
    }
    selectedFile = file;
    if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
    }
    previewUrl = URL.createObjectURL(file);
    preview.src = previewUrl;
    preview.hidden = false;
    placeholder.hidden = true;
    messageBox.textContent = "";
    clearResult();
    setBusy(false);
});

submitButton.addEventListener("click", async () => {
    if (!selectedFile) {
        messageBox.textContent = "请先拍照或选择照片";
        return;
    }

    messageBox.textContent = "";
    clearResult();
    setBusy(true);

    try {
        const photo = await preparePhoto(selectedFile);
        const form = new FormData();
        form.append("photo", photo);

        const response = await fetch("/api/checkin", {
            method: "POST",
            body: form,
        });
        const payload = await response.json().catch(() => ({}));

        if (response.ok && payload.result === "ok") {
            showResult(
                "ok",
                "签到成功",
                `${payload.name}，相似度 ${formatSimilarity(payload.similarity)}，时间 ${formatTime(payload.time)}`,
            );
            resetSelection();
            return;
        }

        if (response.ok && payload.result === "not_found") {
            showResult(
                "not-found",
                "未找到匹配人员",
                "请确认管理员已录入标准照，或换一张正面清晰照片重试。",
            );
            return;
        }

        if (response.status === 503) {
            const seconds = Number(response.headers.get("Retry-After") || 2);
            showResult("error", "识别服务繁忙", `请 ${seconds} 秒后重试。`);
            scheduleRetry(seconds);
            return;
        }

        showResult("error", "签到失败", errorText(payload.error, response.status));
    } catch (error) {
        showResult("error", "网络异常", "请检查网络后重试。");
    } finally {
        setBusy(false);
    }
});

async function preparePhoto(file) {
    if (!("createImageBitmap" in window)) {
        return file;
    }
    try {
        const bitmap = await createImageBitmap(file);
        const maxSide = 1600;
        const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(bitmap.width * scale));
        canvas.height = Math.max(1, Math.round(bitmap.height * scale));
        canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        bitmap.close();

        let quality = 0.85;
        let blob = await canvasToBlob(canvas, quality);
        while (blob.size > 2 * 1024 * 1024 && quality > 0.5) {
            quality -= 0.1;
            blob = await canvasToBlob(canvas, quality);
        }
        if (!(blob instanceof Blob) || blob.size > 2 * 1024 * 1024) {
            return file;
        }
        return new File([blob], "checkin.jpg", {type: "image/jpeg"});
    } catch (error) {
        return file;
    }
}

function canvasToBlob(canvas, quality) {
    return new Promise((resolve, reject) => {
        canvas.toBlob(
            (blob) => (blob ? resolve(blob) : reject(new Error("toBlob failed"))),
            "image/jpeg",
            quality,
        );
    });
}

function setBusy(busy) {
    submitButton.disabled = busy || !selectedFile || retryActive;
    choosePhotoButton.disabled = busy;
    submitButton.textContent = busy ? "识别中..." : "提交签到";
}

function scheduleRetry(seconds) {
    retryActive = true;
    clearTimeout(retryTimer);
    retryTimer = setTimeout(() => {
        retryActive = false;
        setBusy(false);
    }, Math.max(1, seconds) * 1000);
}

function resetSelection() {
    selectedFile = null;
    photoInput.value = "";
    if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
    }
    previewUrl = null;
    preview.hidden = true;
    preview.removeAttribute("src");
    placeholder.hidden = false;
    setBusy(false);
}

function showResult(kind, title, detail) {
    resultBox.hidden = false;
    resultBox.className = `result ${kind}`;
    resultBox.replaceChildren();

    const heading = document.createElement("strong");
    heading.textContent = title;
    const body = document.createElement("div");
    body.textContent = detail;
    resultBox.append(heading, body);
}

function clearResult() {
    resultBox.hidden = true;
    resultBox.replaceChildren();
}

function formatSimilarity(value) {
    const number = Number(value);
    return Number.isFinite(number) ? `${(number * 100).toFixed(1)}%` : "";
}

function formatTime(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) {
        return value || "";
    }
    return date.toLocaleString("zh-CN", {hour12: false});
}

function errorText(code, status) {
    const messages = {
        face_count: "照片中需要恰好一张人脸。",
        face_too_small: "人脸太小，请靠近一点重新拍照。",
        invalid_photo: "照片格式不支持或已损坏。",
        photo_too_large: "照片太大，请重新拍摄。",
        photo_required: "请选择照片。",
        recognition_busy: "识别服务繁忙，请稍后重试。",
        recognition_unavailable: "识别服务暂时不可用。",
        storage_unavailable: "存储服务暂时不可用。",
        request_too_large: "照片太大，请重新拍摄。",
    };
    if (messages[code]) {
        return messages[code];
    }
    if (status === 413) {
        return "照片太大，请重新拍摄。";
    }
    return "请稍后重试。";
}
