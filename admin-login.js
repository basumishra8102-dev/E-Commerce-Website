const loginForm = document.getElementById("admin-login-form");
const message = document.getElementById("login-message");

loginForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;

    message.textContent = "Logging in...";

    try {
        const response = await fetch("/api/admin-login", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                username: username,
                password: password
            })
        });

        const data = await response.json();

        if (response.ok && data.success) {
            window.location.href = "/admin";
        } else {
            message.textContent = data.error || "Login failed.";
        }
    } catch (error) {
        message.textContent = "Server se connection nahi ho pa raha.";
        console.error(error);
    }
});