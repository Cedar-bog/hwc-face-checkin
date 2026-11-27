const csrfMeta = document.querySelector('meta[name="csrf-token"]');
const csrfToken = csrfMeta ? csrfMeta.content : "";

const personsBody = document.getElementById("persons-body");
const personsTotal = document.getElementById("persons-total");
const personsPageLabel = document.getElementById("persons-page");
const personsPrev = document.getElementById("persons-prev");
const personsNext = document.getElementById("persons-next");
const personForm = document.getElementById("person-form");
const personMessage = document.getElementById("person-message");

const checkinsBody = document.getElementById("checkins-body");
const checkinsTotal = document.getElementById("checkins-total");
const checkinsPageLabel = document.getElementById("checkins-page");
const checkinsPrev = document.getElementById("checkins-prev");
const checkinsNext = document.getElementById("checkins-next");
const checkinDate = document.getElementById("checkin-date");
const checkinFilter = document.getElementById("checkin-filter");
const checkinReset = document.getElementById("checkin-reset");
const checkinMessage = document.getElementById("checkin-message");

const logoutButton = document.getElementById("logout");

const state = {
    personsPage: 1,
    personsPages: 0,
    checkinsPage: 1,
    checkinsPages: 0,
    date: "",
};

document.addEventListener("DOMContentLoaded", () => {
    void loadPersons(1);
    void loadCheckins(1);
});

personsPrev.addEventListener("click", () => {
    if (state.personsPage > 1) {
        void loadPersons(state.personsPage - 1);
    }
});

personsNext.addEventListener("click", () => {
    if (state.personsPage < state.personsPages) {
        void loadPersons(state.personsPage + 1);
    }
});

checkinsPrev.addEventListener("click", () => {
    if (state.checkinsPage > 1) {
        void loadCheckins(state.checkinsPage - 1);
    }
});

checkinsNext.addEventListener("click", () => {
    if (state.checkinsPage < state.checkinsPages) {
        void loadCheckins(state.checkinsPage + 1);
    }
});

checkinFilter.addEventListener("click", () => {
    state.date = checkinDate.value;
    void loadCheckins(1);
});

checkinReset.addEventListener("click", () => {
    checkinDate.value = "";
    state.date = "";
    void loadCheckins(1);
});

personForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    setMessage(personMessage, "");

    const formData = new FormData(personForm);
    const photo = formData.get("photo");
    if (!photo || !photo.size) {
        setMessage(personMessage, "请选择标准照");
        return;
    }

    const button = personForm.querySelector("button[type=submit]");
    button.disabled = true;
    button.textContent = "录入中...";

    try {
        const response = await apiFetch("/api/persons", {
            method: "POST",
            headers: {"X-CSRF-Token": csrfToken},
            body: formData,
        });
        const payload = await response.json().catch(() => ({}));
        if (response.status === 201) {
            personForm.reset();
            setMessage(personMessage, "录入成功", true);
            await loadPersons(1);
            return;
        }
        setMessage(personMessage, errorText(payload.error, response.status));
    } catch (error) {
        setMessage(personMessage, "网络异常，请稍后重试");
    } finally {
        button.disabled = false;
        button.textContent = "录入人员";
    }
});

personsBody.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action=delete]");
    if (!button) {
        return;
    }
    void deletePerson(button.dataset.id, button.dataset.name);
});

logoutButton.addEventListener("click", async () => {
    logoutButton.disabled = true;
    try {
        const response = await fetch("/api/logout", {
            method: "POST",
            headers: {"X-CSRF-Token": csrfToken},
        });
        if (response.ok || response.status === 401) {
            window.location.href = "/login";
            return;
        }
        window.location.reload();
    } catch (error) {
        logoutButton.disabled = false;
    }
});

async function loadPersons(page) {
    try {
        const response = await apiFetch(`/api/persons?page=${page}&size=10`);
        if (!response.ok) {
            throw new Error("load failed");
        }
        const data = await response.json();
        state.personsPage = data.page || page;
        state.personsPages = data.pages || 0;
        personsTotal.textContent = `共 ${data.total || 0} 人`;
        renderPersons(data.items || []);
        updatePager(
            personsPrev,
            personsNext,
            personsPageLabel,
            state.personsPage,
            state.personsPages,
        );
    } catch (error) {
        setMessage(personMessage, "加载人员列表失败");
    }
}

async function loadCheckins(page) {
    try {
        const params = new URLSearchParams({page: String(page), size: "10"});
        if (state.date) {
            params.set("date", state.date);
        }
        const response = await apiFetch(`/api/checkins?${params.toString()}`);
        if (!response.ok) {
            const payload = await response.json().catch(() => ({}));
            throw new Error(payload.error || "load failed");
        }
        const data = await response.json();
        state.checkinsPage = data.page || page;
        state.checkinsPages = data.pages || 0;
        checkinsTotal.textContent = `共 ${data.total || 0} 条`;
        renderCheckins(data.items || []);
        updatePager(
            checkinsPrev,
            checkinsNext,
            checkinsPageLabel,
            state.checkinsPage,
            state.checkinsPages,
        );
    } catch (error) {
        setMessage(checkinMessage, "加载签到记录失败");
    }
}

async function deletePerson(id, name) {
    if (!window.confirm(`确定删除 ${name} 吗？`)) {
        return;
    }
    try {
        const response = await apiFetch(`/api/persons/${id}`, {
            method: "DELETE",
            headers: {"X-CSRF-Token": csrfToken},
        });
        if (response.status === 204 || response.status === 404) {
            const nextPage =
                state.personsPage > 1 ? Math.max(1, state.personsPage - 1) : 1;
            await loadPersons(nextPage);
            setMessage(personMessage, "删除成功", true);
            return;
        }
        const payload = await response.json().catch(() => ({}));
        setMessage(personMessage, errorText(payload.error, response.status));
    } catch (error) {
        setMessage(personMessage, "网络异常，请稍后重试");
    }
}

function renderPersons(items) {
    personsBody.replaceChildren();
    if (!items.length) {
        personsBody.append(emptyRow(6, "暂无人员"));
        return;
    }
    for (const item of items) {
        const row = document.createElement("tr");
        row.append(
            imageCell(item.image_url),
            textCell(item.name),
            textCell(item.student_no),
            textCell(item.dept || "-"),
            textCell(formatTime(item.created_at)),
        );

        const actionCell = document.createElement("td");
        const button = document.createElement("button");
        button.type = "button";
        button.className = "secondary";
        button.dataset.action = "delete";
        button.dataset.id = String(item.id);
        button.dataset.name = item.name;
        button.textContent = "删除";
        actionCell.append(button);
        row.append(actionCell);
        personsBody.append(row);
    }
}

function renderCheckins(items) {
    checkinsBody.replaceChildren();
    if (!items.length) {
        checkinsBody.append(emptyRow(5, "暂无签到记录"));
        return;
    }
    for (const item of items) {
        const row = document.createElement("tr");
        row.append(
            imageCell(item.image_url),
            textCell(item.name),
            textCell(item.student_no),
            textCell(formatSimilarity(item.similarity)),
            textCell(formatTime(item.created_at)),
        );
        checkinsBody.append(row);
    }
}

function imageCell(url) {
    const cell = document.createElement("td");
    if (!url) {
        const empty = document.createElement("div");
        empty.className = "thumb empty";
        empty.textContent = "无";
        cell.append(empty);
        return cell;
    }
    const image = document.createElement("img");
    image.className = "thumb";
    image.src = url;
    image.alt = "";
    image.loading = "lazy";
    cell.append(image);
    return cell;
}

function textCell(value) {
    const cell = document.createElement("td");
    cell.textContent = value == null ? "" : String(value);
    return cell;
}

function emptyRow(columns, text) {
    const row = document.createElement("tr");
    row.className = "empty-row";
    const cell = document.createElement("td");
    cell.colSpan = columns;
    cell.textContent = text;
    row.append(cell);
    return row;
}

function updatePager(prev, next, label, page, pages) {
    prev.disabled = pages <= 1 || page <= 1;
    next.disabled = pages <= 1 || page >= pages;
    label.textContent = pages > 0 ? `${page} / ${pages}` : "0 / 0";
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

function setMessage(element, text, success = false) {
    element.textContent = text;
    element.classList.toggle("success", success);
    element.classList.toggle("error", !success);
}

function errorText(code, status) {
    const messages = {
        invalid_name: "姓名格式不正确",
        invalid_student_no: "学号格式不正确",
        invalid_dept: "部门名称过长",
        student_no_exists: "学号已存在",
        face_count: "标准照需要恰好一张人脸",
        face_too_small: "人脸太小，请换一张清晰照片",
        invalid_photo: "照片格式不支持或已损坏",
        photo_too_large: "照片太大",
        photo_required: "请选择标准照",
        recognition_busy: "识别服务繁忙，请稍后重试",
        recognition_unavailable: "识别服务暂时不可用",
        storage_unavailable: "存储服务暂时不可用",
        csrf_failed: "会话已过期，请刷新页面",
        unauthorized: "登录已过期，请重新登录",
        invalid_date: "日期格式不正确",
    };
    if (messages[code]) {
        return messages[code];
    }
    if (status === 409) {
        return "数据冲突，请检查学号是否重复";
    }
    return "操作失败，请稍后重试";
}

async function apiFetch(url, options = {}) {
    const response = await fetch(url, options);
    if (response.status === 401) {
        window.location.href = "/login";
        throw new Error("unauthorized");
    }
    return response;
}
