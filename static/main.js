// MarketHub - minimal client-side validation.
// All real work (register, login, cart, orders) is done by the Flask backend.
document.addEventListener("DOMContentLoaded", function () {

    const registerForm = document.getElementById("registerForm");
    if (!registerForm) return;

    registerForm.addEventListener("submit", function (event) {
        const fullName = document.getElementById("full_name").value.trim();
        const phone = document.getElementById("phone").value.trim();
        const password = document.getElementById("password").value;
        const confirmPassword = document.getElementById("confirm_password").value;

        let error = "";
        if (fullName.length < 2) error = "Please enter a valid full name.";
        else if (!/^[6-9][0-9]{9}$/.test(phone)) error = "Enter a valid 10-digit mobile number.";
        else if (password.length < 8) error = "Password must contain at least 8 characters.";
        else if (password !== confirmPassword) error = "Passwords do not match.";

        if (error) {
            event.preventDefault();   // block only when invalid
            alert(error);
        }
        // valid -> form submits normally to POST /register
    });
});