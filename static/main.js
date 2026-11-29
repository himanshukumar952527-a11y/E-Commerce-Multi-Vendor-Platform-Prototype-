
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


// =====================================
// MarketHub - Delete Product Modal
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const deleteModal = document.getElementById("deleteModal");
    const cancelDelete = document.getElementById("cancelDelete");
    const confirmDelete = document.getElementById("confirmDelete");
    const deleteMessage = document.getElementById("deleteProductMessage");
    const tableBody = document.getElementById("productsTableBody");

    if (!deleteModal || !tableBody) return;

    let selectedProductRow = null;

    // Open Modal
    tableBody.addEventListener("click", function (event) {

        const deleteButton = event.target.closest(".delete-btn");

        if (!deleteButton) return;

        selectedProductRow = deleteButton.closest("tr");

        const productName = selectedProductRow
            .querySelector(".product-info strong")
            .textContent.trim();

        deleteMessage.textContent =
            `Are you sure you want to delete "${productName}"? This action cannot be undone.`;

        deleteModal.style.display = "flex";

    });

    // Close Modal - Cancel
    cancelDelete.addEventListener("click", function () {

        deleteModal.style.display = "none";
        selectedProductRow = null;

    });

    // Delete Product - Confirm
    confirmDelete.addEventListener("click", function () {

        if (!selectedProductRow) return;

        selectedProductRow.remove();

        selectedProductRow = null;
        deleteModal.style.display = "none";

        updateProductSummary();

    });

    // Close Modal on Background Click
    deleteModal.addEventListener("click", function (event) {

        if (event.target === deleteModal) {
            deleteModal.style.display = "none";
            selectedProductRow = null;
        }

    });

    // Update Product Counts
    function updateProductSummary() {

        const rows = Array.from(tableBody.querySelectorAll("tr"));

        const totalProducts = rows.length;

        const activeProducts = rows.filter(row =>
            row.dataset.status === "active"
        ).length;

        const draftProducts = rows.filter(row =>
            row.dataset.status === "draft"
        ).length;

        const summaryCards = document.querySelectorAll(".summary-card h2");

        summaryCards[0].textContent = totalProducts;
        summaryCards[1].textContent = activeProducts;
        summaryCards[2].textContent = draftProducts;

        if (totalProducts === 0) {
            document.getElementById("emptyProducts").style.display = "block";
        }

    }

});


// =====================================
// MarketHub - Edit Product Functionality
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const editModal = document.getElementById("editModal");
    const editForm = document.getElementById("editProductForm");
    const cancelEdit = document.getElementById("cancelEdit");
    const tableBody = document.getElementById("productsTableBody");

    if (!editModal || !editForm || !tableBody) return;

    let selectedProductRow = null;

    // Open Edit Modal and Load Product Details
    tableBody.addEventListener("click", function (event) {

        const editButton = event.target.closest(".edit-btn");

        if (!editButton) return;

        selectedProductRow = editButton.closest("tr");

        const productName = selectedProductRow.querySelector(".product-info strong");
        const category = selectedProductRow.cells[1];
        const price = selectedProductRow.cells[2];
        const stock = selectedProductRow.cells[3];

        const status = selectedProductRow.dataset.status;

        document.getElementById("editProductName").value =
            productName.textContent.trim();

        document.getElementById("editProductCategory").value =
            category.textContent.trim();

        document.getElementById("editProductPrice").value =
            price.textContent.replace(/[₹,]/g, "").trim();

        document.getElementById("editProductStock").value =
            stock.textContent.trim();

        document.getElementById("editProductStatus").value = status;

        editModal.style.display = "flex";

    });

    // Close Modal
    cancelEdit.addEventListener("click", function () {

        editModal.style.display = "none";
        selectedProductRow = null;
        editForm.reset();

    });

    // Save Updated Product Details
    editForm.addEventListener("submit", function (event) {

        event.preventDefault();

        if (!selectedProductRow) return;

        const name = document.getElementById("editProductName").value.trim();
        const category = document.getElementById("editProductCategory").value.trim();
        const price = parseFloat(document.getElementById("editProductPrice").value);
        const stock = Number(document.getElementById("editProductStock").value);
        const status = document.getElementById("editProductStatus").value;

        if (name.length < 3 || !category) {
            alert("Please enter a valid product name and category.");
            return;
        }

        if (!Number.isFinite(price) || price <= 0) {
            alert("Please enter a valid selling price.");
            return;
        }

        if (!Number.isInteger(stock) || stock < 0) {
            alert("Stock must be a non-negative whole number.");
            return;
        }

        // Update Table
        selectedProductRow.querySelector(".product-info strong").textContent = name;

        selectedProductRow.cells[1].textContent = category;
        selectedProductRow.cells[2].textContent =
            "₹" + price.toLocaleString("en-IN");

        selectedProductRow.cells[3].textContent = stock;

        selectedProductRow.dataset.status = status;

        const statusElement = selectedProductRow.querySelector(".status");

        statusElement.textContent =
            status.charAt(0).toUpperCase() + status.slice(1);

        statusElement.className = "status status-" + status;

        // Close Modal
        editModal.style.display = "none";
        selectedProductRow = null;
        editForm.reset();

        // Update Summary
        updateProductCounts();

        // Reapply Search and Status Filter
        const searchInput = document.getElementById("productSearch");
        const statusFilter = document.getElementById("statusFilter");

        if (searchInput) {
            searchInput.dispatchEvent(new Event("input"));
        }

        if (statusFilter) {
            statusFilter.dispatchEvent(new Event("change"));
        }

    });

    // Update Summary Cards
    function updateProductCounts() {

        const rows = tableBody.querySelectorAll("tr");

        let active = 0;
        let draft = 0;

        rows.forEach(function (row) {

            if (row.dataset.status === "active") active++;
            if (row.dataset.status === "draft") draft++;

        });

        const summary = document.querySelectorAll(".summary-card h2");

        summary[0].textContent = rows.length;
        summary[1].textContent = active;
        summary[2].textContent = draft;

    }

});

// search and stock filter

// =====================================
// MarketHub - Inventory Search & Filter
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const searchInput = document.getElementById("inventorySearch");
    const statusFilter = document.getElementById("inventoryFilter");
    const tableBody = document.getElementById("inventoryTableBody");
    const emptyMessage = document.getElementById("inventoryEmpty");

    if (!searchInput || !statusFilter || !tableBody) return;

    function filterInventory() {

        const searchValue = searchInput.value.trim().toLowerCase();
        const selectedStatus = statusFilter.value;

        const rows = tableBody.querySelectorAll("tr");
        let visibleCount = 0;

        rows.forEach(function (row) {

            const rowText = row.textContent.toLowerCase();
            const stockStatus = row.dataset.stock;

            const matchesSearch = rowText.includes(searchValue);

            const matchesStatus =
                selectedStatus === "all" ||
                stockStatus === selectedStatus;

            if (matchesSearch && matchesStatus) {
                row.style.display = "";
                visibleCount++;
            } else {
                row.style.display = "none";
            }

        });

        if (emptyMessage) {
            emptyMessage.style.display =
                visibleCount === 0 ? "block" : "none";
        }

    }

    searchInput.addEventListener("input", filterInventory);
    statusFilter.addEventListener("change", filterInventory);

});

// =====================================
// MarketHub - Update Inventory Stock
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const tableBody = document.getElementById("inventoryTableBody");
    const stockModal = document.getElementById("stockModal");
    const stockForm = document.getElementById("stockForm");

    if (!tableBody || !stockModal || !stockForm) return;

    const cancelStock = document.getElementById("cancelStock");
    const stockInput = document.getElementById("newStockQuantity");

    let selectedRow = null;

    // Open Stock Modal
    tableBody.addEventListener("click", function (event) {

        const button = event.target.closest(".update-stock-btn");

        if (!button) return;

        selectedRow = button.closest("tr");

        const productName = selectedRow.cells[0].textContent.trim();
        const currentStock = selectedRow.querySelector(".stock-quantity").textContent.trim();

        document.getElementById("stockProductName").textContent =
            "Product: " + productName;

        stockInput.value = currentStock;

        stockModal.style.display = "flex";

    });

    // Close Modal
    cancelStock.addEventListener("click", function () {

        stockModal.style.display = "none";
        selectedRow = null;
        stockForm.reset();

    });

    // Save Stock
    stockForm.addEventListener("submit", function (event) {

        event.preventDefault();

        if (!selectedRow) return;

        const quantity = Number(stockInput.value);

        if (!Number.isInteger(quantity) || quantity < 0) {
            alert("Please enter a valid stock quantity.");
            return;
        }

        selectedRow.querySelector(".stock-quantity").textContent = quantity;

        const statusElement = selectedRow.querySelector(".stock-status");

        let status;
        let statusText;
        let statusClass;

        if (quantity === 0) {
            status = "out-of-stock";
            statusText = "Out of Stock";
            statusClass = "stock-out";
        } else if (quantity <= 10) {
            status = "low-stock";
            statusText = "Low Stock";
            statusClass = "stock-low";
        } else {
            status = "in-stock";
            statusText = "In Stock";
            statusClass = "stock-in";
        }

        selectedRow.dataset.stock = status;

        statusElement.textContent = statusText;
        statusElement.className = "stock-status " + statusClass;

        stockModal.style.display = "none";
        selectedRow = null;
        stockForm.reset();

        updateInventorySummary();
        applyInventoryFilters();

    });

    // Update Summary Cards
    function updateInventorySummary() {

        const rows = tableBody.querySelectorAll("tr");

        let inStock = 0;
        let lowStock = 0;
        let outOfStock = 0;

        rows.forEach(function (row) {

            if (row.dataset.stock === "in-stock") inStock++;
            if (row.dataset.stock === "low-stock") lowStock++;
            if (row.dataset.stock === "out-of-stock") outOfStock++;

        });

        document.getElementById("totalProducts").textContent = rows.length;
        document.getElementById("inStockProducts").textContent = inStock;
        document.getElementById("lowStockProducts").textContent = lowStock;
        document.getElementById("outOfStockProducts").textContent = outOfStock;

    }

    // Reapply Search and Filter
    function applyInventoryFilters() {

        const searchInput = document.getElementById("inventorySearch");
        const statusFilter = document.getElementById("inventoryFilter");

        if (searchInput) {
            searchInput.dispatchEvent(new Event("input"));
        }

        if (statusFilter) {
            statusFilter.dispatchEvent(new Event("change"));
        }

    }

});

document.addEventListener("DOMContentLoaded", function () {

    const searchInput = document.getElementById("orderSearch");
    const statusFilter = document.getElementById("orderStatusFilter");
    const tableBody = document.getElementById("ordersTableBody");
    const emptyOrders = document.getElementById("emptyOrders");

    if (!searchInput || !statusFilter || !tableBody) return;

    function filterOrders() {

        const searchValue = searchInput.value.trim().toLowerCase();
        const selectedStatus = statusFilter.value;

        const rows = tableBody.querySelectorAll("tr");
        let visibleCount = 0;

        rows.forEach(function (row) {

            const rowText = row.textContent.toLowerCase();

            const statusElement = row.querySelector(".order-status");

            const orderStatus = statusElement
                ? statusElement.textContent.trim().toLowerCase()
                : "";

            const matchesSearch = rowText.includes(searchValue);

            const matchesStatus =
                selectedStatus === "all" ||
                orderStatus === selectedStatus;

            if (matchesSearch && matchesStatus) {
                row.style.display = "";
                visibleCount++;
            } else {
                row.style.display = "none";
            }
        });

        if (emptyOrders) {
            emptyOrders.style.display =
                visibleCount === 0 ? "block" : "none";
        }
    }

    searchInput.addEventListener("input", filterOrders);
    statusFilter.addEventListener("change", filterOrders);

});

document.addEventListener("DOMContentLoaded", function () {

    const tableBody = document.getElementById("ordersTableBody");
    const modal = document.getElementById("orderDetailsModal");
    const content = document.getElementById("orderDetailsContent");
    const closeButton = document.getElementById("closeOrderModal");

    if (!tableBody || !modal || !content || !closeButton) return;

    const orderData = {
        MH1001: {
            customer: "Rahul Sharma",
            date: "28 Nov 2026",
            items: [
                { name: "Casual Sports Shoes", quantity: 1, price: 1299 },
                { name: "Premium Backpack", quantity: 1, price: 1201 }
            ]
        },
        MH1002: {
            customer: "Priya Verma",
            date: "28 Nov 2026",
            items: [
                { name: "Wireless Headphones", quantity: 2, price: 1400 },
                { name: "Smart Watch", quantity: 1, price: 1400 }
            ]
        },
        MH1003: {
            customer: "Amit Kumar",
            date: "27 Nov 2026",
            items: [
                { name: "Wireless Headphones", quantity: 1, price: 1499 }
            ]
        },
        MH1004: {
            customer: "Neha Singh",
            date: "26 Nov 2026",
            items: [
                { name: "Casual Sports Shoes", quantity: 1, price: 1500 },
                { name: "Premium Backpack", quantity: 1, price: 1600 }
            ]
        },
        MH1005: {
            customer: "Rohit Gupta",
            date: "25 Nov 2026",
            items: [
                { name: "Premium Backpack", quantity: 1, price: 899 }
            ]
        }
    };

    tableBody.addEventListener("click", function (event) {

        const button = event.target.closest(".view-btn");
        if (!button) return;

        const row = button.closest("tr");
        const orderId = row.cells[0].textContent.replace("#", "").trim();
        const data = orderData[orderId];

        if (!data) {
            alert("Order details not found.");
            return;
        }

        const status = row.querySelector(".order-status").textContent.trim();
        const total = row.cells[4].textContent.trim();

        const productsHTML = data.items.map(function (item) {
            return `
                <div class="detail-product">
                    <strong>${item.name}</strong>
                    <div>Quantity: ${item.quantity}</div>
                    <div>Price: ₹${item.price.toLocaleString("en-IN")}</div>
                </div>
            `;
        }).join("");

        content.innerHTML = `
            <div class="detail-row">
                <span class="detail-label">Order ID</span>
                <span class="detail-value">#${orderId}</span>
            </div>

            <div class="detail-row">
                <span class="detail-label">Customer</span>
                <span class="detail-value">${data.customer}</span>
            </div>

            <div class="detail-row">
                <span class="detail-label">Order Date</span>
                <span class="detail-value">${data.date}</span>
            </div>

            <div class="detail-row">
                <span class="detail-label">Order Status</span>
                <span class="detail-value">${status}</span>
            </div>

            <h3 class="detail-heading">Products</h3>
            ${productsHTML}

            <div class="detail-row">
                <span class="detail-label">Total Amount</span>
                <span class="detail-value">${total}</span>
            </div>
        `;

        modal.style.display = "flex";
    });

    closeButton.addEventListener("click", function () {
        modal.style.display = "none";
    });

    modal.addEventListener("click", function (event) {
        if (event.target === modal) {
            modal.style.display = "none";
        }
    });

});

document.addEventListener("DOMContentLoaded", function () {

    const tableBody = document.getElementById("ordersTableBody");
    const modal = document.getElementById("updateStatusModal");
    const form = document.getElementById("updateStatusForm");

    if (!tableBody || !modal || !form) return;

    const closeButton = document.getElementById("closeStatusModal");
    const statusInput = document.getElementById("newOrderStatus");
    const selectedOrder = document.getElementById("selectedOrderId");

    let selectedRow = null;

    tableBody.addEventListener("click", function (event) {

        const button = event.target.closest(".update-order-btn");
        if (!button) return;

        selectedRow = button.closest("tr");

        const orderId = selectedRow.cells[0].textContent.trim();
        const currentStatus = selectedRow
            .querySelector(".order-status")
            .textContent.trim().toLowerCase();

        selectedOrder.textContent = "Order: " + orderId;
        statusInput.value = currentStatus;
        modal.style.display = "flex";
    });

    closeButton.addEventListener("click", closeModal);

    modal.addEventListener("click", function (event) {
        if (event.target === modal) closeModal();
    });

    function closeModal() {
        modal.style.display = "none";
        selectedRow = null;
        form.reset();
    }

    form.addEventListener("submit", function (event) {

        event.preventDefault();

        if (!selectedRow) return;

        const newStatus = statusInput.value;

        if (!newStatus) {
            alert("Please select a status.");
            return;
        }

        const statusElement = selectedRow.querySelector(".order-status");

        const statusNames = {
            pending: "Pending",
            confirmed: "Confirmed",
            processing: "Processing",
            shipped: "Shipped",
            delivered: "Delivered",
            cancelled: "Cancelled"
        };

        statusElement.textContent = statusNames[newStatus];
        statusElement.className = "order-status " + newStatus;

        updateOrderSummary();

        closeModal();

        // Reapply active search and status filters
        const searchInput = document.getElementById("orderSearch");
        const statusFilter = document.getElementById("orderStatusFilter");

        if (searchInput) {
            searchInput.dispatchEvent(new Event("input"));
        }

        if (statusFilter) {
            statusFilter.dispatchEvent(new Event("change"));
        }

        alert("Order status updated successfully!");
    });

    function updateOrderSummary() {

        const rows = tableBody.querySelectorAll("tr");

        let pending = 0;
        let processing = 0;
        let delivered = 0;

        rows.forEach(function (row) {

            const status = row.querySelector(".order-status")
                .textContent.trim().toLowerCase();

            if (status === "pending") pending++;
            if (status === "processing") processing++;
            if (status === "delivered") delivered++;
        });

        document.getElementById("totalOrders").textContent = rows.length;
        document.getElementById("pendingOrders").textContent = pending;
        document.getElementById("processingOrders").textContent = processing;
        document.getElementById("deliveredOrders").textContent = delivered;
    }

});
// ==========================================
// VENDOR SALES - SEARCH AND PAYMENT FILTER
// ==========================================

document.addEventListener("DOMContentLoaded", function () {

    const searchInput = document.getElementById("salesSearch");
    const paymentFilter = document.getElementById("paymentFilter");
    const tableBody = document.getElementById("salesTableBody");
    const emptyMessage = document.getElementById("emptySales");

    if (!searchInput || !paymentFilter || !tableBody) return;

    function filterSales() {

        const searchValue = searchInput.value.trim().toLowerCase();
        const selectedStatus = paymentFilter.value.toLowerCase();

        const rows = tableBody.querySelectorAll("tr");
        let visibleCount = 0;

        rows.forEach(function (row) {

            const rowText = row.textContent.toLowerCase();

            const matchesSearch = rowText.includes(searchValue);

            const matchesStatus =
                selectedStatus === "all" ||
                rowText.includes(selectedStatus);

            if (matchesSearch && matchesStatus) {
                row.style.display = "";
                visibleCount++;
            } else {
                row.style.display = "none";
            }
        });

        if (emptyMessage) {
            emptyMessage.style.display =
                visibleCount === 0 ? "block" : "none";
        }
    }

    searchInput.addEventListener("input", filterSales);
    paymentFilter.addEventListener("change", filterSales);

});