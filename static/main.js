
document.addEventListener("DOMContentLoaded", function () {

    const searchInput = document.getElementById("searchInput");
    const searchButton = document.getElementById("searchButton");
    const productGrid = document.getElementById("productGrid");
    const productCards = Array.from(
        document.querySelectorAll(".product-card")
    );

    const cartButton = document.querySelector(".cart-btn");
    const categoryCards = document.querySelectorAll(".category-card");

    let cartCount = 0;

    // 1. SEARCH PRODUCTS

    function searchProducts() {

        const searchText = searchInput.value.trim().toLowerCase();
        let visibleCount = 0;

        productCards.forEach(function (card) {

            const productName = card.querySelector("h3")
                .textContent.toLowerCase();

            const categoryName = card.querySelector(".product-category")
                .textContent.toLowerCase();

            const matches =
                productName.includes(searchText) ||
                categoryName.includes(searchText);

            card.style.display = matches ? "" : "none";

            if (matches) {
                visibleCount++;
            }

        });

        const oldMessage = document.getElementById("noProductsMessage");

        if (oldMessage) {
            oldMessage.remove();
        }

        if (visibleCount === 0) {

            const message = document.createElement("p");

            message.id = "noProductsMessage";
            message.textContent = "No products found. Try another search.";
            message.style.textAlign = "center";
            message.style.padding = "30px";
            message.style.color = "#7B8495";

            productGrid.appendChild(message);
        }

    }

    searchButton.addEventListener("click", searchProducts);

    searchInput.addEventListener("input", searchProducts);

    searchInput.addEventListener("keydown", function (event) {

        if (event.key === "Enter") {
            searchProducts();
        }

    });


    // 2. CATEGORY FILTER

    categoryCards.forEach(function (category) {

        category.addEventListener("click", function () {

            const selectedCategory = category.querySelector("h3")
                .textContent.trim().toLowerCase();

            searchInput.value = selectedCategory;

            searchProducts();

            document.getElementById("products").scrollIntoView({
                behavior: "smooth"
            });

        });

    });


    // 3. ADD TO CART

    document.querySelectorAll(".add-cart-btn").forEach(function (button) {

        button.addEventListener("click", function () {

            cartCount++;

            cartButton.textContent = `Cart 🛒 (${cartCount})`;

            const originalText = button.textContent;

            button.textContent = "Added ✓";
            button.style.background = "#DDF5E5";
            button.style.color = "#168044";

            setTimeout(function () {

                button.textContent = originalText;
                button.style.background = "";
                button.style.color = "";

            }, 1000);

        });

    });


    // 4. INITIAL CART COUNT

    cartButton.textContent = `Cart 🛒 (${cartCount})`;

});

// Registration Form Validation
const registerForm = document.getElementById("registerForm");

if (registerForm) {
    registerForm.addEventListener("submit", function (event) {
        event.preventDefault();

        const fullName = document.getElementById("full_name").value.trim();
        const phone = document.getElementById("phone").value.trim();
        const password = document.getElementById("password").value;
        const confirmPassword = document.getElementById("confirm_password").value;

        if (fullName.length < 2) {
            alert("Please enter a valid full name.");
            return;
        }

        if (!/^[0-9]{10}$/.test(phone)) {
            alert("Please enter a valid 10-digit phone number.");
            return;
        }

        if (password.length < 8) {
            alert("Password must contain at least 8 characters.");
            return;
        }

        if (password !== confirmPassword) {
            alert("Password and Confirm Password do not match.");
            return;
        }

        alert("Registration form validated successfully! Backend integration is coming soon.");
        registerForm.reset();
    });
}

// =====================================
// MarketHub - Add Product Form Validation
// =====================================

const addProductForm = document.getElementById("addProductForm");

if (addProductForm) {

    addProductForm.addEventListener("submit", function (event) {

        event.preventDefault();

        const productName = document.getElementById("product_name").value.trim();
        const category = document.getElementById("category").value;
        const description = document.getElementById("description").value.trim();

        const price = parseFloat(document.getElementById("price").value);
        const mrpValue = document.getElementById("mrp").value;
        const mrp = mrpValue === "" ? null : parseFloat(mrpValue);

        const imageInput = document.getElementById("product_images");
        const images = imageInput.files;

        if (productName.length < 3) {
            alert("Product name must contain at least 3 characters.");
            return;
        }

        if (!category) {
            alert("Please select a product category.");
            return;
        }

        if (description.length < 10) {
            alert("Product description must contain at least 10 characters.");
            return;
        }

        if (!Number.isFinite(price) || price <= 0) {
            alert("Please enter a valid selling price.");
            return;
        }

        if (mrp !== null && (!Number.isFinite(mrp) || mrp <= 0)) {
            alert("Please enter a valid MRP.");
            return;
        }

        if (mrp !== null && mrp < price) {
            alert("MRP cannot be lower than the selling price.");
            return;
        }

        if (images.length > 5) {
            alert("You can upload a maximum of 5 images.");
            return;
        }

        for (const image of images) {

            const allowedTypes = [
                "image/jpeg",
                "image/png",
                "image/webp"
            ];

            if (!allowedTypes.includes(image.type)) {
                alert("Only JPG, PNG and WEBP images are allowed.");
                return;
            }

            if (image.size > 5 * 1024 * 1024) {
                alert("Each image must be smaller than 5 MB.");
                return;
            }
        }

        alert("Product details validated successfully! Backend integration is coming soon.");

        addProductForm.reset();

    });

}
//
// Manage Products: Search and Status Filter
document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.getElementById("productSearch");
    const statusFilter = document.getElementById("statusFilter");
    const tableBody = document.getElementById("productsTableBody");
    const emptyProducts = document.getElementById("emptyProducts");

    if (!searchInput || !statusFilter || !tableBody) return;

    function filterProducts() {
        const searchValue = searchInput.value.toLowerCase().trim();
        const selectedStatus = statusFilter.value.toLowerCase();

        const rows = tableBody.querySelectorAll("tr");
        let visibleCount = 0;

        rows.forEach(function (row) {
            const rowText = row.textContent.toLowerCase();
            const statusElement = row.querySelector(".status");

            const productStatus = statusElement
                ? statusElement.textContent.toLowerCase().trim()
                : "";

            const matchesSearch = rowText.includes(searchValue);
            const matchesStatus =
                selectedStatus === "all" ||
                productStatus === selectedStatus;

            if (matchesSearch && matchesStatus) {
                row.style.display = "";
                visibleCount++;
            } else {
                row.style.display = "none";
            }
        });

        if (emptyProducts) {
            emptyProducts.style.display =
                visibleCount === 0 ? "block" : "none";
        }
    }

    searchInput.addEventListener("input", filterProducts);
    statusFilter.addEventListener("change", filterProducts);
});