const form = document.getElementById("login-form");
const errorBox = document.getElementById("login-error");
const submitButton = form.querySelector("button[type=submit]");

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox.textContent = "";
    submitButton.disabled = true;

    const data = new FormData(form);
    try {
        const response = await fetch("/api/login", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                username: data.get("username"),
                password: data.get("password"),
            }),
        });

        if (response.ok) {
            window.location.href = "/admin";
            return;
        }
        if (response.status === 429) {
            errorBox.textContent = "尝试次数过多，请稍后再试";
            return;
        }
        errorBox.textContent = "用户名或密码错误";
    } catch (error) {
        errorBox.textContent = "网络异常，请稍后重试";
    } finally {
        submitButton.disabled = false;
    }
});
