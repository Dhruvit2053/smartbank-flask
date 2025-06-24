// smartbank/static/js/script.js

// 📂 SmartBank JavaScript Interactions

document.addEventListener('DOMContentLoaded', function () {
    console.log('✅ SmartBank document is ready!');

    // ✅ Format transfer amount to 2 decimal places on blur
    const transferAmountInput = document.getElementById('amount');
    if (transferAmountInput) {
        transferAmountInput.addEventListener('blur', function () {
            let value = parseFloat(this.value);
            if (!isNaN(value)) {
                this.value = value.toFixed(2);
            }
        });
    }

    // ⚠️ Delete button confirmation prompt
    const deleteButtons = document.querySelectorAll('.btn-delete');
    deleteButtons.forEach(button => {
        button.addEventListener('click', function (event) {
            if (!confirm('Are you sure you want to delete this item?')) {
                event.preventDefault();
            }
        });
    });

    // 🔔 Auto-hide alert messages after 5 seconds
    const alerts = document.querySelectorAll('.alert-auto-dismiss');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.classList.add('fade');
            setTimeout(() => {
                alert.remove();
            }, 500); // Allow fade to complete
        }, 5000); // Dismiss after 5s
    });

    // 🖱️ Add highlight to active nav link (optional, based on URL)
    const currentUrl = window.location.pathname;
    const navLinks = document.querySelectorAll('.nav-link');
    navLinks.forEach(link => {
        if (link.getAttribute('href') === currentUrl) {
            link.classList.add('active');
        }
    });
});
