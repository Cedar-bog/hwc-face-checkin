const logoutButton = document.getElementById("logout");

logoutButton.addEventListener("click", async () => {
  logoutButton.disabled = true;
  try {
    const response = await fetch("/api/logout", {
      method: "POST",
      headers: { "X-CSRF-Token": window.CSRF_TOKEN || "" },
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
