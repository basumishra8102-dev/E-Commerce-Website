function formatInvoiceDate(dateValue) {
    if (!dateValue) {
        return "N/A";
    }

    const date = new Date(dateValue);

    if (Number.isNaN(date.getTime())) {
        return "N/A";
    }

    return date.toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric"
    });
}
console.log("ADMIN JS LOADED");

const ordersBody = document.getElementById("orders-body");
const orderCount = document.getElementById("order-count");
const adminMessage = document.getElementById("admin-message");
const searchOrders = document.getElementById("search-orders");
const filterStatus = document.getElementById("filter-status");

const totalOrdersElement = document.getElementById("total-orders");
const totalSalesElement = document.getElementById("total-sales");
const pendingOrdersElement = document.getElementById("pending-orders");
const deliveredOrdersElement = document.getElementById("delivered-orders");

let allOrders = [];

async function loadOrders() {
    console.log("LOAD ORDERS FUNCTION STARTED");

    try {
        const response = await fetch("/api/orders");

        if (!response.ok) {
            throw new Error("Could not load orders");
        }

        const orders = await response.json();

        if (!Array.isArray(orders)) {
            throw new Error("Orders data is not a list");
        }

        allOrders = orders;

        console.log("Orders loaded:", allOrders);
        console.log("Orders count:", allOrders.length);

        updateSummaryCards();
        filterOrders();

        adminMessage.textContent = "";

    } catch (error) {
        console.error("Error loading orders:", error);
        adminMessage.textContent =
            "Unable to load orders. Please refresh the page.";
    }
}

function updateSummaryCards() {
    if (totalOrdersElement) {
        totalOrdersElement.textContent = allOrders.length;
    }

    const totalSales = allOrders.reduce(function(sum, order) {
        return sum + Number(order.total || 0);
    }, 0);

    if (totalSalesElement) {
        totalSalesElement.textContent =
            "₹" + totalSales.toLocaleString("en-IN", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            });
    }

    if (pendingOrdersElement) {
        pendingOrdersElement.textContent = allOrders.filter(function(order) {
            return (order.status || "Pending") === "Pending";
        }).length;
    }

    if (deliveredOrdersElement) {
        deliveredOrdersElement.textContent = allOrders.filter(function(order) {
            return order.status === "Delivered";
        }).length;
    }
}

function filterOrders() {
    const searchText = searchOrders
        ? searchOrders.value.toLowerCase().trim()
        : "";

    const selectedStatus = filterStatus
        ? filterStatus.value
        : "All";

    const filteredOrders = allOrders.filter(function(order) {
        const customerName = (order.customer_name || "").toLowerCase();

        const matchesSearch =
            String(order.id).includes(searchText) ||
            customerName.includes(searchText);

        const matchesStatus =
            selectedStatus === "All" ||
            (order.status || "Pending") === selectedStatus;

        return matchesSearch && matchesStatus;
    });

    renderOrders(filteredOrders);
}
function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, function (character) {
        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        };

        return entities[character];
    });
}
function renderOrders(orders) {
    if (!ordersBody) {
        console.error('Element with ID "orders-body" was not found.');
        return;
    }

    ordersBody.replaceChildren();

    if (orderCount) {
        orderCount.textContent =
            "Showing " + orders.length +
            " of " + allOrders.length + " orders";
    }

    if (orders.length === 0) {
        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 9;
        cell.textContent = allOrders.length === 0
            ? "No orders found."
            : "No matching orders found.";

        row.appendChild(cell);
        
        ordersBody.appendChild(row);

        return;
    }

    orders.forEach(function(order) {
        const row = document.createElement("tr");

        const products = Array.isArray(order.products)
            ? order.products
            : [];
            const productText = products.map(function(product) {
            return (product.name || product.title || "Product") +
                " x " + (product.quantity || 1);
        }).join(", ");

        const values = [
            order.id,
            order.customer_name || "",
            order.phone || "",
            order.address || "",
            "₹" + Number(order.total || 0).toLocaleString("en-IN", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            }),
            productText,
            order.created_at || ""
        ];

        values.forEach(function(value) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.appendChild(cell);
        });

        // Order status dropdown
        const statusCell = document.createElement("td");
        const statusSelect = document.createElement("select");

        const statuses = ["Pending", "Shipped", "Delivered","Cancelled"];

        statuses.forEach(function(status) {
            const option = document.createElement("option");

            option.value = status;
            option.textContent = status;
            option.selected = (order.status || "Pending") === status;

            statusSelect.appendChild(option);
        });

        statusSelect.addEventListener("change", async function() {
            const previousStatus = order.status || "Pending";
            const newStatus = statusSelect.value;

            statusSelect.disabled = true;

            if (adminMessage) {
                adminMessage.textContent = "Updating order status...";
            }

try {
            const response = await fetch(
                "/api/orders/" + order.id + "/status",
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        status: newStatus
                    })
                }
            );

            const result = await response.json();

            console.log("Status API response:", result);

            if (!response.ok) {
                throw new Error(
                    result.error || "Status update failed"
                );
            }

            order.status = result.status || newStatus;

            updateSummaryCards();
            filterOrders();

            if (adminMessage) {
                adminMessage.textContent =
                    result.message ||
                    "Order #" + order.id +
                    " status updated successfully.";
            }

            alert(
                "Order #" + order.id +
                " status updated to " + order.status
            );

        } catch (error) {
            console.error("Status update error:", error);

            order.status = previousStatus;
            statusSelect.value = previousStatus;

            if (adminMessage) {
                adminMessage.textContent =
                    error.message || "Could not update status.";
            }

            alert("Error: " + error.message);

        } finally {
            statusSelect.disabled = false;
        }
        });
if (order.status === "Cancelled") {
    statusSelect.disabled = true;
    statusSelect.title = "Cancelled orders cannot be changed";
}
        statusCell.appendChild(statusSelect);
        // View Order Details button
        const actionsCell = document.createElement("td");
        const detailsButton = document.createElement("button");

        detailsButton.textContent = "View Details";
detailsButton.addEventListener("click", function () {
    console.log("ORDER VIEW DETAILS BUTTON CLICKED");
    const modal = document.getElementById("order-details-modal");
    const modalContent = document.getElementById("modal-order-content");

    if (!modal || !modalContent) {
        console.error("Order details modal elements not found.");
        return;
    }

    let products = order.products;

    if (typeof products === "string") {
        try {
            products = JSON.parse(products);
        } catch (error) {
            products = [];
        }
    }

    if (!Array.isArray(products)) {
        products = [];
    }

    function makeTextElement(tag, text) {
        const element = document.createElement(tag);
        element.textContent = text;
        return element;
    }

    function makeInfoCard(title, lines, wide) {
        const card = document.createElement("section");
        card.className = "order-detail-card" + (wide ? " order-detail-wide" : "");
        card.appendChild(makeTextElement("h3", title));

        lines.forEach(function (line) {
            const p = document.createElement("p");
            p.appendChild(makeTextElement("strong", line[0] + ": "));
            p.appendChild(document.createTextNode(line[1] || "N/A"));
            card.appendChild(p);
        });

        return card;
    }

    modalContent.replaceChildren();

    const grid = document.createElement("div");
    grid.className = "order-detail-grid";

    grid.appendChild(makeInfoCard("Customer Information", [
        ["Order ID", order.id],
        ["Name", order.customer_name],
        ["Email", order.email],
        ["Phone", order.phone],
        ["Address", order.address]
    ]));

    grid.appendChild(makeInfoCard("Order Information", [
        ["Date", order.created_at],
        ["Status", order.status || "Pending"]
    ]));

    const productCard = document.createElement("section");
    productCard.className = "order-detail-card order-detail-wide";
    productCard.appendChild(makeTextElement("h3", "Products"));

    const table = document.createElement("table");
    table.className = "order-products-table";

    const thead = document.createElement("thead");
    const headerRow = document.createElement("tr");

    ["Product", "Quantity", "Unit Price", "Subtotal"].forEach(function (label) {
        headerRow.appendChild(makeTextElement("th", label));
    });

    thead.appendChild(headerRow);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");

    if (products.length === 0) {
        const row = document.createElement("tr");
        const cell = makeTextElement("td", "No product details available.");
        cell.colSpan = 4;
        row.appendChild(cell);
        tbody.appendChild(row);
    } else {
        products.forEach(function (product) {
            const row = document.createElement("tr");
            const name = product.name || product.title || "Product";
            const quantity = Number(product.quantity || 1);
            const price = Number(product.price || 0);

            [
                name,
                quantity,
                "₹" + price.toLocaleString("en-IN"),
                "₹" + (price * quantity).toLocaleString("en-IN")
            ].forEach(function (value) {
                row.appendChild(makeTextElement("td", String(value)));
            });

            tbody.appendChild(row);
        });
    }

    table.appendChild(tbody);
    productCard.appendChild(table);
    grid.appendChild(productCard);

    const total = document.createElement("div");
    total.className = "order-modal-total";
    total.appendChild(makeTextElement("span", "Total Amount"));
    total.appendChild(makeTextElement(
        "span",
        "₹" + Number(order.total || 0).toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        })
    ));

   modalContent.appendChild(grid);
modalContent.appendChild(total);

// Print Invoice button
const printButton = document.createElement("button");
printButton.textContent = "Print Invoice";
printButton.type = "button";
printButton.className = "print-invoice-button";

printButton.addEventListener("click", function () {
    console.log("Print Invoice button clicked");
    const invoiceWindow = window.open("", "_blank");

    if (!invoiceWindow) {
        alert("Please allow pop-ups to print the invoice.");
        return;
    }

    const productRows = products.map(function (product) {
        const name = product.name || product.title  || "Product";
        const quantity = Number(product.quantity || 1);
        const price = Number(product.price || 0);
        const subtotal = price * quantity;

        return `
            <tr>
                <td>${escapeHtml(name)}</td>
                <td>${quantity}</td>
                <td>₹${price.toLocaleString("en-IN")}</td>
                <td>₹${subtotal.toLocaleString("en-IN")}</td>
            </tr>
        `;
    }).join("");
invoiceWindow.document.write(`
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Invoice - Order #${escapeHtml(order.id)}</title>

        <style>
            * {
                box-sizing: border-box;
            }

           body {
    font-family: Arial, sans-serif;
    color: #1f2937;
    margin: 0;
    padding: 35px 20px;
    background: #f1f5f9;
}

.invoice {
    width: 100%;
    max-width: 820px;
    margin: 20px auto;
    padding: 45px 50px;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    box-shadow: 0 5px 24px rgba(15, 23, 42, 0.08);
}

.top {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 25px;
    padding-bottom: 25px;
    border-bottom: 3px solid #1d4ed8;
}

.company h1 {
    color: #1d4ed8;
    margin: 0 0 14px;
    font-size: 27px;
}

.company p,
.invoice-meta p {
    margin: 8px 0;
    font-size: 13px;
    line-height: 1.6;
}

.invoice-title {
    text-align: right;
    min-width: 190px;
}

.section-title {
    margin: 30px 0 15px;
    padding-bottom: 10px;
    border-bottom: 1px solid #dbe3ef;
    color: #1d4ed8;
    font-size: 17px;
}

.customer {
    line-height: 2;
    font-size: 14px;
    padding: 18px 20px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    overflow-wrap: anywhere;
}

table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 20px;
}

th,
td {
    padding: 14px 12px;
    text-align: left;
    border-bottom: 1px solid #e2e8f0;
}

th {
    background: #1d4ed8;
    color: white;
    font-size: 13px;
}

td {
    font-size: 13px;
}

.summary {
    width: 300px;
    max-width: 100%;
    margin: 25px 0 0 auto;
    padding: 20px;
    background: #eff6ff;
    border: 1px solid #bfdbfe;
    border-radius: 8px;
}

.footer {
    margin-top: 45px;
    padding-top: 18px;
    border-top: 1px solid #dbe3ef;
    text-align: center;
    color: #64748b;
    font-size: 12px;
    line-height: 1.8;
}

@media print {
    @page {
        size: A4;
        margin: 12mm;
    }

    body {
        padding: 0;
        background: white;
    }

    .invoice {
        width: 100%;
        max-width: none;
        margin: 0 auto;
        padding: 15px;
        border: none;
        border-radius: 0;
        box-shadow: none;
    }

    .customer,
    .summary {
        print-color-adjust: exact;
        -webkit-print-color-adjust: exact;
    }

    th {
        print-color-adjust: exact;
        -webkit-print-color-adjust: exact;
    }
}

@media screen and (max-width: 600px) {
    body {
        padding: 12px;
    }

    .invoice {
        margin: 0 auto;
        padding: 22px 16px;
    }

    .top {
        flex-direction: column;
        gap: 20px;
    }

    .invoice-title {
        text-align: left;
    }

    th,
    td {
        padding: 8px 5px;
        font-size: 11px;
    }
}

            .invoice {
                max-width: 900px;
                margin: auto;
            }

            .top {
                display: flex;
                justify-content: space-between;
                align-items: flex-start;
                gap: 20px;
                padding-bottom: 22px;
                border-bottom: 3px solid #1d4ed8;
            }

            .company h1 {
                color: #1d4ed8;
                margin: 0 0 10px;
                font-size: 30px;
            }

            .company p, .invoice-meta p {
                margin: 5px 0;
                font-size: 13px;
            }

            .invoice-title {
                text-align: right;
            }

            .invoice-title h2 {
                margin: 0 0 10px;
                font-size: 27px;
                letter-spacing: 2px;
            }

            .section-title {
                margin: 28px 0 12px;
                padding-bottom: 8px;
                border-bottom: 1px solid #d1d5db;
                color: #1d4ed8;
                font-size: 17px;
            }

            .customer {
                line-height: 1.8;
                font-size: 14px;
                overflow-wrap: anywhere;
            }

            table {
                width: 100%;
                border-collapse: collapse;
                margin-top: 18px;
            }

            th {
                background: #1d4ed8;
                color: white;
                text-align: left;
                padding: 12px 10px;
                font-size: 13px;
            }

            td {
                padding: 12px 10px;
                border-bottom: 1px solid #e5e7eb;
                font-size: 13px;
                overflow-wrap: anywhere;
            }

            .summary {
                width: 320px;
                max-width: 100%;
                margin: 22px 0 0 auto;
                padding: 18px;
                background: #eff6ff;
                border-radius: 8px;
            }

            .summary p {
                display: flex;
                justify-content: space-between;
                gap: 12px;
                margin: 0;
                font-size: 18px;
                font-weight: bold;
            }

            .footer {
                margin-top: 45px;
                padding-top: 15px;
                border-top: 1px solid #d1d5db;
                text-align: center;
                color: #6b7280;
                font-size: 12px;
                line-height: 1.7;
            }

            @media print {
                body {
                    padding: 0;
                }

                .invoice {
                    max-width: none;
                }

                .summary {
                    background: #eff6ff !important;
                    print-color-adjust: exact;
                    -webkit-print-color-adjust: exact;
                }

                th {
                    background: #1d4ed8 !important;
                    color: white !important;
                    print-color-adjust: exact;
                    -webkit-print-color-adjust: exact;
                }

                tr {
                    break-inside: avoid;
                }
            }

            @media screen and (max-width: 600px) {
                body {
                    padding: 15px;
                }

                .top {
                    flex-direction: column;
                }
                    .invoice-title {
                    text-align: left;
                }

                th, td {
                    padding: 8px 5px;
                    font-size: 11px;
                }
            }
        </style>
    </head>

    <body>
        <main class="invoice">
            <header class="top">
                <div class="company">
                    <h1>BM Private Limited</h1>
                    <p>New Ashok Nagar, New Delhi</p>
                    <p>Phone: 8102405990</p>
                    <p>Email: basumishra8102@gmail.com</p>
                </div>

                <div class="invoice-title">
                    <h2>INVOICE</h2>
                    <div class="invoice-meta">
                        <p><strong>Invoice No:</strong> INV-${escapeHtml(order.id)}</p>
                        <p><strong>Order ID:</strong> #${escapeHtml(order.id)}</p>
                        <p><strong>Date:</strong> ${escapeHtml(formatInvoiceDate(order.created_at))}</p>
                        <p><strong>Status:</strong> ${escapeHtml(order.status || "Pending")}</p>
                    </div>
                </div>
            </header>

            <h3 class="section-title">Bill To</h3>

            <div class="customer">
                <strong>${escapeHtml(order.customer_name || "N/A")}</strong><br>
                Email: ${escapeHtml(order.email || "N/A")}<br>
                Phone: ${escapeHtml(order.phone || "N/A")}<br>
                Address: ${escapeHtml(order.address || "N/A")}
            </div>

            <h3 class="section-title">Order Items</h3>

            <table>
                <thead>
                    <tr>
                        <th>Product</th>
                        <th>Qty</th>
                        <th>Unit Price</th>
                        <th>Subtotal</th>
                    </tr>
                </thead>
                <tbody>
                    ${productRows || '<tr><td colspan="4">No product details available.</td></tr>'}
                </tbody>
            </table>

            <div class="summary">
                <p>
                    <span>Total Amount</span>
                    <span>₹${Number(order.total || 0).toLocaleString("en-IN", {
                        minimumFractionDigits: 2,
                        maximumFractionDigits: 2
                    })}</span>
                </p>
            </div>

            <footer class="footer">
                <strong>Thank you for shopping with BM Private Limited!</strong><br>
                This invoice was generated electronically.
            </footer>
        </main>

   <script>
            window.onload = function () {
                window.focus();
                setTimeout(function () {
                    window.print();
                }, 500);
            };
        <\/script> 
    </body>
    </html>
`);
console.log("Invoice HTML length:", invoiceWindow.document.documentElement.outerHTML.length);
console.log("Invoice page title:", invoiceWindow.document.title);
invoiceWindow.document.close();
});

modalContent.appendChild(printButton);

modal.hidden = false;
console.log("Modal hidden:", modal.hidden);
console.log("Modal display:", window.getComputedStyle(modal).display);
console.log("Modal visibility:", window.getComputedStyle(modal).visibility);
console.log("Modal dimensions:", modal.getBoundingClientRect());
console.log("Modal content:", modalContent.innerHTML);
const rect = modal.getBoundingClientRect();

console.log("Modal position:", {
    
    top: rect.top,
    left: rect.left,
    width: rect.width,
    height: rect.height,
    zIndex: window.getComputedStyle(modal).zIndex
});
const modalBox = modal.querySelector(".order-modal-content");

console.log("Modal box display:", window.getComputedStyle(modalBox).display);
console.log("Modal box visibility:", window.getComputedStyle(modalBox).visibility);
console.log("Modal box dimensions:", modalBox.getBoundingClientRect());
console.log("Modal box opacity:", window.getComputedStyle(modalBox).opacity);
    document.body.style.overflow = "hidden";
});

        actionsCell.appendChild(detailsButton);
        row.appendChild(actionsCell);
        row.appendChild(statusCell);
        ordersBody.appendChild(row);
    });
}

// Search orders while typing
if (searchOrders) {
    searchOrders.addEventListener("input", filterOrders);
}

// Filter orders by status
if (filterStatus) {
    filterStatus.addEventListener("change", filterOrders);
}

// Load orders when the page opens
loadOrders();
document.addEventListener("DOMContentLoaded", function () {
    const logoutButton = document.getElementById("logout-btn");

    if (!logoutButton) {
        console.log("Logout button not found");
        return;
    }

    logoutButton.addEventListener("click", async function () {
        console.log("Logout button clicked");

        try {
            const response = await fetch("/api/admin-logout", {
                method: "POST",
                credentials: "same-origin"
            });

            console.log("Logout response:", response.status);

            if (response.ok) {
                window.location.href = "/admin-login";
            } else {
                alert("Logout failed. Status: " + response.status);
            }
        } catch (error) {
            console.error("Logout error:", error);
            alert("Logout request failed. Check the server.");
        }
    });
});
/* ===== Product Management ===== */

const addProductForm = document.getElementById("add-product-form");
const productMessage = document.getElementById("product-message");

if (addProductForm) {
    addProductForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const product = {
            name: document.getElementById("product-name").value.trim(),
            price: document.getElementById("product-price").value,
            stock: document.getElementById("product-stock").value,
            description: document.getElementById("product-description").value.trim(),
            image_url: document.getElementById("product-image").value.trim()
        };

        try {
            const response = await fetch("/api/products", {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(product)
            });

            const result = await response.json();

            if (response.ok) {
                productMessage.textContent = "Product added successfully!";
                productMessage.style.color = "green";
                addProductForm.reset();
            } else {
                productMessage.textContent = result.error || "Could not add product.";
                productMessage.style.color = "red";
            }
        } catch (error) {
            console.error("Add product error:", error);
            productMessage.textContent = "Server connection failed.";
            productMessage.style.color = "red";
        }
    });
}
/* ===== Display Saved Products ===== */

async function loadProducts() {
    const productsBody = document.getElementById("products-body");
    const productsCount = document.getElementById("products-count");

    if (!productsBody || !productsCount) return;

    try {
        const response = await fetch("/api/products", {
            credentials: "same-origin"
        });

        if (response.status === 401) {
            window.location.replace("/admin-login");
            return;
        }

        if (!response.ok) {
            throw new Error("Could not load products");
        }

        const products = await response.json();
window.allAdminProducts = products;
        productsBody.replaceChildren();

        productsCount.textContent =
            "Total Products: " + products.length;

        if (products.length === 0) {
            productsCount.textContent = "No products added yet.";
            return;
        }
products.forEach(function (product) {
    const row = document.createElement("tr");

    [
        product.id,
        product.name,
        "₹" + Number(product.price).toLocaleString("en-IN"),
        product.stock,
        product.description || "-"
    ].forEach(function (value) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
    });

    const actionsCell = document.createElement("td");

    const editButton = document.createElement("button");
    editButton.textContent = "Edit";
    editButton.type = "button";

    editButton.addEventListener("click", async function () {
        const name = prompt("Product name:", product.name);
        if (name === null) return;

        const price = prompt("Product price:", product.price);
        if (price === null) return;

        const stock = prompt("Stock quantity:", product.stock);
        if (stock === null) return;

        const image_url = prompt(
    "Product Image URL:",
    product.image_url || ""
);

if (image_url === null) return;
        const updatedProduct = {
            name: name.trim(),
            price: price,
            stock: stock,
            description: product.description || "",
            image_url: image_url.trim()
        };

        try {
            const response = await fetch(
                "/api/products/" + product.id,
                {
                    method: "PUT",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(updatedProduct)
                }
            );

            const result = await response.json();

            if (response.status === 401) {
                window.location.replace("/admin-login");
                return;
            }

            if (!response.ok) {
                alert(result.error || "Could not update product.");
                return;
            }

            alert("Product updated successfully!");
            loadProducts();

        } catch (error) {
            console.error(error);
            alert("Server connection failed.");
        }
    });

    const deleteButton = document.createElement("button");
    deleteButton.textContent = "Delete";
    deleteButton.type = "button";

    deleteButton.addEventListener("click", async function () {
        if (!confirm(
            "Delete " + product.name + "? This removes it from the products list."
        )) {
            return;
        }

        try {
            const response = await fetch(
                "/api/products/" + product.id,
                {
                    method: "DELETE",
                    credentials: "same-origin"
                }
            );

            const result = await response.json();

            if (response.status === 401) {
                window.location.replace("/admin-login");
                return;
            }

            if (!response.ok) {
                alert(result.error || "Could not delete product.");
                return;
            }

            alert("Product deleted successfully!");
            loadProducts();

        } catch (error) {
            console.error(error);
            alert("Server connection failed.");
        }
    });

    actionsCell.appendChild(editButton);
    actionsCell.appendChild(document.createTextNode(" "));
    actionsCell.appendChild(deleteButton);
    row.appendChild(actionsCell);

    productsBody.appendChild(row);
});
applyProductFilters();
} catch (error) {
console.error("Load products error:", error);
productsCount.textContent = "Could not load products.";
  } 
}
loadProducts()
/* ===== Product Search + Inventory Filter ===== */
function applyProductFilters() {

    const searchInput = document.getElementById("search-products");
    const filterSelect = document.getElementById("filter-products");
    const sortSelect = document.getElementById("sort-products");

    const productsBody = document.getElementById("products-body");
    const productsCount = document.getElementById("products-count");

    if (!productsBody || !productsCount) return;

    const searchTerm = searchInput
        ? searchInput.value.trim().toLowerCase()
        : "";

    const selectedFilter = filterSelect
        ? filterSelect.value
        : "all";

    const selectedSort = sortSelect
        ? sortSelect.value
        : "newest";

    // Get all product rows
    const rows = Array.from(productsBody.querySelectorAll("tr"));

    // Product Sorting
    rows.sort(function(a, b) {

        const idA = Number(a.cells[0].textContent);
        const idB = Number(b.cells[0].textContent);

        const priceA = Number(
            a.cells[2].textContent.replace(/[^\d.-]/g, "")
        );

        const priceB = Number(
            b.cells[2].textContent.replace(/[^\d.-]/g, "")
        );

        if (selectedSort === "price-low") {
            return priceA - priceB;
        }

        if (selectedSort === "price-high") {
            return priceB - priceA;
        }

        return idB - idA;
    });

    // Reorder product rows
    rows.forEach(function(row) {
        productsBody.appendChild(row);
    });

    // Search and Inventory Filter
    let visibleCount = 0;

    rows.forEach(function(row) {

        const productName =
            row.cells[1].textContent.trim().toLowerCase();

        const stock = Number(row.cells[3].textContent);

        const matchesSearch = productName.includes(searchTerm);

        let matchesStock = true;

        if (selectedFilter === "in-stock") {
            matchesStock = stock > 5;
        }
        else if (selectedFilter === "low-stock") {
            matchesStock = stock >= 1 && stock <= 5;
        }
        else if (selectedFilter === "out-of-stock") {
            matchesStock = stock === 0;
        }

        const isVisible = matchesSearch && matchesStock;

        row.style.display = isVisible ? "" : "none";

        if (isVisible) {
            visibleCount++;
        }

    });

    productsCount.textContent =
        "Showing " + visibleCount + " of " + rows.length + " products";
}

// Search Event
const productSearchInput =
    document.getElementById("search-products");

if (productSearchInput) {
    productSearchInput.addEventListener("input", applyProductFilters);
}

// Inventory Filter Event
const productFilterSelect =
    document.getElementById("filter-products");

if (productFilterSelect) {
    productFilterSelect.addEventListener("change", applyProductFilters);
}

// Sorting Event
const productSortSelect =
    document.getElementById("sort-products");

if (productSortSelect) {
    productSortSelect.addEventListener("change", applyProductFilters);
}
// Load All Product Reviews for Admin
async function loadAdminProductReviews() {
    const container = document.getElementById("admin-reviews-list");

    try {
        const response = await fetch("/api/admin/product-reviews");

        const reviews = await response.json();

        container.replaceChildren();

        if (!response.ok) {
            container.textContent =
                reviews.message || reviews.error  ||"Unable to load reviews.";
            return;
        }

        if (reviews.length === 0) {
            container.textContent = "No customer reviews available.";
            return;
        }

        reviews.forEach(function(item) {
            const card = document.createElement("div");

            const product = document.createElement("h3");
            product.textContent = "Product: " + item.product_name;

            const customer = document.createElement("p");
            customer.textContent = "Customer: " + item.customer_name;

            const rating = document.createElement("p");
            rating.textContent =
                "Rating: " + "⭐".repeat(item.rating) +
                " (" + item.rating + "/5)";

            const review = document.createElement("p");
            review.textContent = "Review: " + item.review;

            const date = document.createElement("small");
            date.textContent = "Date: " + item.created_at;

            card.appendChild(product);
            card.appendChild(customer);
            card.appendChild(rating);
            card.appendChild(review);
            card.appendChild(date);

            card.style.border = "1px solid #ddd";
            card.style.padding = "15px";
            card.style.marginBottom = "15px";
            card.style.borderRadius = "8px";
// Delete Review Button
const deleteButton = document.createElement("button");
deleteButton.type = "button";
deleteButton.textContent = "Delete Review";

deleteButton.addEventListener("click", async function() {
    if (!confirm("Are you sure you want to delete this review?")) {
        return;
    }

    try {
        const deleteResponse = await fetch(
            `/api/admin/product-reviews/${item.id}`,
            {
                method: "DELETE"
            }
        );

        const deleteResult = await deleteResponse.json();

        if (!deleteResponse.ok) {
            alert(deleteResult.message || "Unable to delete review.");
            return;
        }

        alert(deleteResult.message);
        loadAdminProductReviews();

    } catch (error) {
        console.error("Delete Review Error:", error);
        alert("Unable to delete review.");
    }
});

card.appendChild(deleteButton);
            container.appendChild(card);
        });

    } catch (error) {
        console.error("Admin Reviews Error:", error);
        container.textContent = "Unable to load customer reviews.";
    }
}
// Load Reviews When Admin Dashboard Opens
document.addEventListener("DOMContentLoaded", function () {
    const reviewsContainer = document.getElementById("admin-reviews-list");

    if (reviewsContainer) {
        loadAdminProductReviews();
    }
});
// Load Admin Dashboard Analytics
async function loadAdminAnalytics() {
    try {
        const response = await fetch("/api/admin/analytics");
        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Unable to load analytics.");
        }

        // Display Monthly Revenue
        const revenueContainer =
            document.getElementById("monthly-revenue");

        revenueContainer.replaceChildren();

        if (result.monthly_revenue.length === 0) {
            revenueContainer.textContent = "No sales data available.";
        } else {
            result.monthly_revenue.forEach(function(item) {
                const row = document.createElement("p");

                row.textContent =
                    item.month + " : ₹" +
                    Number(item.revenue).toLocaleString("en-IN");

                revenueContainer.appendChild(row);
            });
        }
// Display Monthly Sales Graph
const salesCanvas = document.getElementById("sales-chart");

if (typeof Chart !== "undefined" && salesCanvas) {

    const monthlyData = [...result.monthly_revenue].reverse();

    const labels = monthlyData.map(function(item) {
        return item.month;
    });

    const revenueData = monthlyData.map(function(item) {
        return Number(item.revenue);
    });

    // Prevent duplicate charts
    if (salesCanvas.chart) {
        salesCanvas.chart.destroy();
    }

    salesCanvas.chart = new Chart(salesCanvas, {
        type: "bar",

        data: {
            labels: labels,

            datasets: [{
                label: "Monthly Revenue (₹)",
                data: revenueData,
                borderWidth: 1
            }]
        },

        options: {
            responsive: true,

            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: "Revenue (₹)"
                    }
                },

                x: {
                    title: {
                        display: true,
                        text: "Month"
                    }
                }
            }
        }
    });
}
        // Display Top Selling Products
        const productsContainer =
            document.getElementById("top-selling-products");

        productsContainer.replaceChildren();

        if (result.top_products.length === 0) {
            productsContainer.textContent =
                "No products sold yet.";
        } else {
            result.top_products.forEach(function(item, index) {
                const row = document.createElement("p");

                row.textContent =
                    (index + 1) + ". " +
                    item.product_name + " - " +
                    item.total_sold + " sold";

                productsContainer.appendChild(row);
            });
        }

    } catch (error) {
        console.error("Analytics Error:", error);
        document.getElementById("monthly-revenue").textContent =
            "Unable to load revenue data.";

        document.getElementById("top-selling-products").textContent =
            "Unable to load product data.";
    }
}

// Load Analytics When Admin Dashboard Opens
document.addEventListener("DOMContentLoaded", function() {
    loadAdminAnalytics();
    loadConversionFunnel();
});
// Load Inventory Overview
async function loadInventoryOverview() {
    try {
        const response = await fetch("/api/admin/inventory");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load inventory.");
        }

        document.getElementById("inventory-total-products").textContent =
            data.total_products;

        document.getElementById("inventory-total-stock").textContent =
            data.total_stock;

        document.getElementById("inventory-low-stock").textContent =
            data.low_stock;

        document.getElementById("inventory-out-of-stock").textContent =
            data.out_of_stock;

    } catch (error) {
        console.error("Inventory Error:", error);
    }
}

// Load inventory when page opens
document.addEventListener("DOMContentLoaded", function() {
    loadInventoryOverview();
    loadLowStockAlerts();
    loadStockProducts();
    loadInventoryHistory();
});
// Load Low Stock Alerts
async function loadLowStockAlerts() {
    const container = document.getElementById("low-stock-alerts");

    try {
        const response = await fetch("/api/admin/low-stock-products");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load low stock products.");
        }

        container.replaceChildren();

        if (data.products.length === 0) {
            container.textContent = "All products have sufficient stock.";
            return;
        }

        data.products.forEach(function(product) {
            const row = document.createElement("p");

            if (product.stock === 0) {
row.classList.add("out-of-stock");
row.textContent =
    "❌ " + product.name + " - Out of Stock";
            } else {
                row.textContent =
                    "⚠️ " + product.name +
                    " - Only " + product.stock + " units left";
            }

            container.appendChild(row);
        });

    } catch (error) {
        console.error("Low Stock Alert Error:", error);
        container.textContent = "Unable to load stock alerts.";
    }
}
// Load Products in Stock Update Dropdown
async function loadStockProducts() {

    const select = document.getElementById("stock-product");

    try {
        const response = await fetch("/api/store-products");
        const products = await response.json();

        if (!response.ok) {
            throw new Error("Unable to load products.");
        }

        select.replaceChildren();

        const defaultOption = document.createElement("option");
        defaultOption.value = "";
        defaultOption.textContent = "Select a product";
        select.appendChild(defaultOption);

        products.forEach(function(product) {

            const option = document.createElement("option");

            option.value = product.id;
            option.textContent =
                product.name + " (Current Stock: " + product.stock + ")";

            select.appendChild(option);
        });

    } catch (error) {
        console.error("Stock Products Error:", error);
        select.replaceChildren();

        const errorOption = document.createElement("option");
        errorOption.value = "";
        errorOption.textContent = "Unable to load products";

        select.appendChild(errorOption);
    }
}
// Handle Stock Update Form
const stockUpdateForm = document.getElementById("stock-update-form");

if (stockUpdateForm) {

    stockUpdateForm.addEventListener("submit", async function(event) {

        event.preventDefault();

        const productId = document.getElementById("stock-product").value;
        const action = document.getElementById("stock-action").value;
        const quantity = Number(
            document.getElementById("stock-quantity").value
        );
        const note = document.getElementById("stock-note").value.trim();

        const message = document.getElementById("stock-update-message");

        if (!productId) {
            message.textContent = "Please select a product.";
            return;
        }

        if (!Number.isSafeInteger(quantity) || quantity <= 0) {
            message.textContent = "Enter a valid positive quantity.";
            return;
        }

        try {

            const response = await fetch("/api/admin/inventory/update", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    product_id: Number(productId),
                    action: action,
                    quantity: quantity,
                    note: note
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Stock update failed.");
            }

            message.textContent =
                result.message +
                " New Stock: " + result.new_stock;

            message.style.color = "green";

            stockUpdateForm.reset();

            await loadStockProducts();
            await loadInventoryOverview();
            await loadLowStockAlerts();

        } catch (error) {

            message.textContent = error.message;
            message.style.color = "red";

        }

    });

}
// Load Inventory Stock History
async function loadInventoryHistory() {

    const tableBody = document.getElementById(
        "inventory-history-body"
    );

    try {

        const response = await fetch(
            "/api/admin/inventory-history"
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || "Unable to load inventory history."
            );
        }

        tableBody.replaceChildren();

        if (data.history.length === 0) {

            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 8;
            cell.textContent = "No inventory history available.";

            row.appendChild(cell);
            tableBody.appendChild(row);

            return;
        }

        data.history.forEach(function(item) {

            const row = document.createElement("tr");

            const values = [
                item.id,
                item.product_name || "Deleted Product",
                item.previous_stock,
                item.changed_stock > 0
                    ? "+" + item.changed_stock
                    : item.changed_stock,
                item.new_stock,
                item.change_type,
                item.note || "-",
                item.created_at
            ];

            values.forEach(function(value) {

                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);

            });

            tableBody.appendChild(row);

        });

    } catch (error) {

        console.error("Inventory History Error:", error);

        tableBody.replaceChildren();

        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 8;
        cell.textContent = "Unable to load inventory history.";

        row.appendChild(cell);
        tableBody.appendChild(row);

    }
}// ===== Load Customer Management List =====

async function loadCustomers() {

    const customersBody = document.getElementById("customers-body");
    const customersCount = document.getElementById("customers-count");

    if (!customersBody || !customersCount) return;

    try {

        const response = await fetch("/api/admin/customers", {
            credentials: "same-origin"
        });

        if (response.status === 401) {
            window.location.replace("/admin-login");
            return;
        }

        if (!response.ok) {
            throw new Error("Could not load customers.");
        }

        const customers = await response.json();

        customersBody.replaceChildren();

        customersCount.textContent =
            "Total Customers: " + customers.length;

        if (customers.length === 0) {
            customersCount.textContent = "No customers registered yet.";
            return;
        }

        customers.forEach(function(customer) {

            const row = document.createElement("tr");

            const values = [
                customer.id,
                customer.name,
                customer.email,
                customer.total_orders,
                "₹" + Number(customer.total_spending).toLocaleString("en-IN"),
                customer.account_status
            ];

            values.forEach(function(value) {

                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);

            });

            // Actions Column
            const actionsCell = document.createElement("td");

            // View Orders Button
            const viewOrdersButton = document.createElement("button");

            viewOrdersButton.textContent = "View Orders";
            viewOrdersButton.type = "button";

            viewOrdersButton.addEventListener("click", function() {

                openCustomerOrders(customer.id, customer.name);

            });

            actionsCell.appendChild(viewOrdersButton);

            // Block / Unblock Button
            const blockButton = document.createElement("button");

            blockButton.type = "button";

            const isBlocked = customer.account_status === "Blocked";

            blockButton.textContent = isBlocked ? "Unblock" : "Block";

            blockButton.style.marginLeft = "8px";

            blockButton.addEventListener("click", async function() {

                const newBlockStatus = !isBlocked;

                const action = newBlockStatus ? "block" : "unblock";

                const confirmed = confirm(
                    "Are you sure you want to " +
                    action +
                    " " + customer.name + "?"
                );

                if (!confirmed) return;

                blockButton.disabled = true;

                try {

                    const response = await fetch(
                        "/api/admin/customers/" + customer.id + "/block",
                        {
                            method: "POST",
                            credentials: "same-origin",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify({
                                is_blocked: newBlockStatus
                            })
                        }
                    );

                    const result = await response.json();

                    if (!response.ok) {
                        throw new Error(
                            result.error || "Could not update customer status."
                        );
                    }

                    alert(result.message);

                    await loadCustomers();

                } catch (error) {

                    alert(error.message);
                    blockButton.disabled = false;

                }

            });

            actionsCell.appendChild(blockButton);

            row.appendChild(actionsCell);


customersBody.appendChild(row);

        });

    } catch (error) {

        console.error("Load Customers Error:", error);
        customersCount.textContent = "Could not load customers.";

    }
}

loadCustomers();
// ===== Load Admin Product Reviews =====

async function loadAdminReviews() {

    const reviewsBody = document.getElementById("admin-reviews-body");
    const reviewsCount = document.getElementById("reviews-count");

    if (!reviewsBody || !reviewsCount) return;

    try {

        const response = await fetch("/api/admin/reviews", {
            credentials: "same-origin"
        });

        if (response.status === 401) {
            window.location.replace("/admin-login");
            return;
        }

        if (!response.ok) {
            throw new Error("Could not load reviews.");
        }

        const reviews = await response.json();

        reviewsBody.replaceChildren();

        reviewsCount.textContent =
            "Total Reviews: " + reviews.length;

        if (reviews.length === 0) {
            reviewsCount.textContent = "No product reviews yet.";
            return;
        }

        reviews.forEach(function(review) {

            const row = document.createElement("tr");

            const values = [
                review.id,
                review.product_name,
                review.customer_name,
                "⭐".repeat(review.rating),
                review.review,
                review.created_at
            ];

            values.forEach(function(value) {

                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);

            });

            const actionCell = document.createElement("td");

            const deleteButton = document.createElement("button");

            deleteButton.textContent = "Delete";
            deleteButton.type = "button";

            deleteButton.addEventListener("click", function() {
                deleteProductReview(review.id);
            });

            actionCell.appendChild(deleteButton);
            row.appendChild(actionCell);

            reviewsBody.appendChild(row);

        });

    } catch (error) {

        console.error("Load Admin Reviews Error:", error);
        reviewsCount.textContent = "Could not load reviews.";

    }
}

loadAdminReviews();
// ===== Open Customer Order History =====

async function openCustomerOrders(customerId, customerName) {

    const modal = document.getElementById("customer-orders-modal");
    const modalContent = document.getElementById("customer-orders-content");
    const modalTitle = document.getElementById("customer-orders-title");

    if (!modal || !modalContent || !modalTitle) {
        console.error("Customer orders modal not found.");
        return;
    }

    modalTitle.textContent = customerName + " - Order History";
    modalContent.textContent = "Loading customer orders...";

    modal.hidden = false;
    document.body.style.overflow = "hidden";

    try {

        const response = await fetch(
            "/api/admin/customers/" + customerId + "/orders",
            {
                credentials: "same-origin"
            }
        );

        if (response.status === 401) {
            window.location.replace("/admin-login");
            return;
        }

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Could not load customer orders."
            );
        }

        const orders = result.orders || [];

        modalContent.replaceChildren();

        if (orders.length === 0) {

            const message = document.createElement("p");
            message.textContent = "This customer has not placed any orders yet.";

            modalContent.appendChild(message);
            return;
        }

        const table = document.createElement("table");
        table.className = "order-products-table";

        const thead = document.createElement("thead");
        const headerRow = document.createElement("tr");

        [
            "Order ID",
            "Date",
            "Products",
            "Total Amount",
            "Status"
        ].forEach(function(title) {

            const th = document.createElement("th");
            th.textContent = title;
            headerRow.appendChild(th);

        });

        thead.appendChild(headerRow);
        table.appendChild(thead);

        const tbody = document.createElement("tbody");

        orders.forEach(function(order) {

            const row = document.createElement("tr");

            let products = order.products;

            if (typeof products === "string") {
                try {
                    products = JSON.parse(products);
                } catch (error) {
                    products = [];
                }
            }

            if (!Array.isArray(products)) {
                products = [];
            }

            const productText = products.map(function(product) {

                return (product.name || product.title || "Product") +
                    " x " + (product.quantity || 1);

            }).join(", ");

            const values = [
                "#" + order.id,
                order.created_at || "-",
                productText || "No product details",
                "₹" + Number(order.total || 0).toLocaleString("en-IN", {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2
                }),
                order.status || "Pending"
            ];

            values.forEach(function(value) {

                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);

            });

            tbody.appendChild(row);

        });

        table.appendChild(tbody);
        modalContent.appendChild(table);

    } catch (error) {

        console.error("Customer Orders Error:", error);
        modalContent.textContent = error.message;

    }
}
// ===== Close Customer Order History Modal =====

function closeCustomerOrdersModal() {

    const modal = document.getElementById("customer-orders-modal");

    if (modal) {
        modal.hidden = true;
    }

    document.body.style.overflow = "";
}

// Close button and backdrop click
document.addEventListener("click", function(event) {

    if (
        event.target.closest("#close-customer-orders") ||
        event.target.id === "customer-orders-backdrop"
    ) {
        closeCustomerOrdersModal();
    }

});
// ===== Delete Product Review =====

async function deleteProductReview(reviewId) {

    const confirmed = confirm(
        "Are you sure you want to delete this review?"
    );

    if (!confirmed) return;

    try {

        const response = await fetch(
            "/api/admin/reviews/" + reviewId,
            {
                method: "DELETE",
                credentials: "same-origin"
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Could not delete review."
            );
        }

        alert(result.message);

        await loadAdminReviews();

    } catch (error) {

        console.error("Delete Review Error:", error);
        alert(error.message);

    }
}

// ===== SALES ANALYTICS DASHBOARD =====

let monthlySalesChart = null;
let dailySalesChart = null;
let orderStatusChart = null;

async function loadSalesAnalytics() {
    const startDate = document.getElementById(
        "analytics-start-date"
    ).value;

    const endDate = document.getElementById(
        "analytics-end-date"
    ).value;

    if (startDate && endDate && startDate > endDate) {
        alert("From Date cannot be after To Date.");
        return;
    }

    let url = "/api/admin/sales-analytics";

    const params = new URLSearchParams();

    if (startDate) params.append("start_date", startDate);
    if (endDate) params.append("end_date", endDate);

    if (params.toString()) {
        url += "?" + params.toString();
    }

    try {
        const response = await fetch(url, {
            credentials: "same-origin"
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.message || "Analytics data could not load."
            );
        }

        // Summary Cards
        document.getElementById(
            "analytics-revenue"
        ).textContent =
            "₹" + Number(data.total_revenue).toLocaleString("en-IN");

        document.getElementById(
            "analytics-orders"
        ).textContent = data.total_orders;

        // Monthly Sales Chart
        const monthlyLabels = data.monthly_sales.map(
            item => item.period
        );

        const monthlyValues = data.monthly_sales.map(
            item => Number(item.sales)
        );

        if (monthlySalesChart) monthlySalesChart.destroy();

        monthlySalesChart = new Chart(
            document.getElementById("monthly-sales-chart"),
            {
                type: "bar",
                data: {
                    labels: monthlyLabels,
                    datasets: [{
                        label: "Monthly Sales (₹)",
                        data: monthlyValues
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true
                }
            }
        );

        // Daily Sales Chart
        const dailyLabels = data.daily_sales.map(
            item => item.period
        );

        const dailyValues = data.daily_sales.map(
            item => Number(item.sales)
        );

        if (dailySalesChart) dailySalesChart.destroy();

        dailySalesChart = new Chart(
            document.getElementById("daily-sales-chart"),
            {
                type: "line",
                data: {
                    labels: dailyLabels,
                    datasets: [{
                        label: "Daily Sales (₹)",
                        data: dailyValues,
                        tension: 0.3
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true
                }
            }
        );

        // Order Status Chart
        const statusLabels = Object.keys(data.status_counts);
        const statusValues = Object.values(data.status_counts);

        if (orderStatusChart) orderStatusChart.destroy();

        orderStatusChart = new Chart(
            document.getElementById("order-status-chart"),
            {
                type: "doughnut",
                data: {
                    labels: statusLabels,
                    datasets: [{
                        data: statusValues
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true
                }
            }
        );

        // Best-Selling Products Table
        const tbody = document.getElementById(
            "best-selling-products-body"
        );

        tbody.innerHTML = "";


if (data.best_selling_products.length === 0) {
            tbody.innerHTML =
                '<tr><td colspan="3">No sales data available.</td></tr>';
        } else {
            data.best_selling_products.forEach(product => {
                const row = document.createElement("tr");

                const nameCell = document.createElement("td");
                nameCell.textContent = product.product_name;

                const quantityCell = document.createElement("td");
                quantityCell.textContent = product.total_quantity;

                const salesCell = document.createElement("td");
                salesCell.textContent =
                    "₹" + Number(product.total_sales).toLocaleString("en-IN");

                row.append(nameCell, quantityCell, salesCell);
                tbody.appendChild(row);
            });
        }

    } catch (error) {
        console.error("Sales Analytics Error:", error);
        alert(error.message);
    }
}

// Apply Date Filter
document.getElementById(
    "apply-analytics-filter"
).addEventListener("click", loadSalesAnalytics);

// Reset Date Filter
document.getElementById(
    "reset-analytics-filter"
).addEventListener("click", function () {
    document.getElementById("analytics-start-date").value = "";
    document.getElementById("analytics-end-date").value = "";

    loadSalesAnalytics();
});
async function loadConversionFunnel() {
    const container = document.getElementById("conversion-funnel");
const periodFilter = document.getElementById("funnel-period");

const selectedPeriod = periodFilter
    ? periodFilter.value
    : "all";
    if (!container) return;

    try {
const response = await fetch(
    "/api/admin/conversion-funnel?period=" + selectedPeriod
);
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load funnel.");
        }

        container.replaceChildren();

        const funnelItems = [
            {
                name: "Product Visitors",
                count: data.visitors,
                color: "#3498db"
            },
            {
                name: "Add to Cart",
                count: data.add_to_cart,
                color: "#9b59b6"
            },
            {
                name: "Checkout Started",
                count: data.checkout_started,
                color: "#f39c12"
            },
            {
                name: "Successful Purchases",
                count: data.purchases,
                color: "#27ae60"
            }
        ];

        funnelItems.forEach(function(item, index) {
            const previousCount =
                index === 0 ? item.count : funnelItems[index - 1].count;

            const visitorPercentage = data.visitors > 0
                ? (item.count / data.visitors) * 100
                : 0;

            const stageConversion = previousCount > 0
                ? (item.count / previousCount) * 100
                : 0;

            const card = document.createElement("div");
            card.className = "funnel-stage";

            const heading = document.createElement("div");
            heading.className = "funnel-heading";

            const name = document.createElement("strong");
            name.className = "funnel-stage-name";
            name.textContent = item.name;

            const count = document.createElement("strong");
            count.className = "funnel-stage-count";
            count.textContent = item.count;

            heading.append(name, count);

            const progressBackground = document.createElement("div");
            progressBackground.className = "funnel-progress-bg";

            const progressBar = document.createElement("div");
            progressBar.className = "funnel-progress-bar";
            progressBar.style.width = visitorPercentage + "%";
            progressBar.style.backgroundColor = item.color;

            progressBackground.appendChild(progressBar);

            const percentage = document.createElement("small");
            percentage.className = "funnel-percentage";

            percentage.textContent =
                index === 0
                    ? "100% of product visitors"
                    : stageConversion.toFixed(2) +
                      "% conversion from previous stage";

            card.append(heading, progressBackground, percentage);
            container.appendChild(card);
        });

        const conversion = document.createElement("h3");
        conversion.className = "funnel-overall-rate";
        conversion.textContent =
            "Overall Conversion Rate: " +
            data.conversion_rate + "%";

        container.appendChild(conversion);

    } catch (error) {
        console.error("Conversion Funnel Error:", error);
        container.textContent =
            "Unable to load conversion analytics.";
    }
}
// Conversion Funnel Date Filter
document.addEventListener("DOMContentLoaded", function() {

    const periodFilter = document.getElementById("funnel-period");

    if (periodFilter) {
        periodFilter.addEventListener("change", function() {
            loadConversionFunnel();
        });
    }

});
// Load Analytics when Admin Dashboard opens
loadSalesAnalytics();
// ===============================
// ADMIN RETURN REQUESTS
// ===============================

function escapeReturnHtml(value) {
    const div = document.createElement("div");
    div.textContent = String(value ?? "");
    return div.innerHTML;
}
// Store all admin return requests
let allReturnRequests = [];
async function loadReturnRequests() {

    const returnsList = document.getElementById("admin-returns-list");
    const returnsMessage = document.getElementById("admin-returns-message");

    if (!returnsList) {
        return;
    }

    returnsList.innerHTML = `
        <tr>
            <td colspan="9">Loading return requests...</td>
        </tr>
    `;

    if (returnsMessage) {
        returnsMessage.textContent = "";
    }

    try {

        const response = await fetch("/api/admin/returns", {
            method: "GET",
            credentials: "same-origin",
            headers: {
                "Accept": "application/json"
            }
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Could not load return requests."
            );
        }

        const returns = Array.isArray(result.returns)
            ? result.returns
            : [];
            allReturnRequests = returns;

        if (returns.length === 0) {

            returnsList.innerHTML = `
                <tr>
                    <td colspan="9">
                        No return requests found.
                    </td>
                </tr>
            `;

            return;
        }

        returnsList.innerHTML = returns.map(item => {

            const id = escapeReturnHtml(item.id);
            const orderId = escapeReturnHtml(item.order_id);
            const product = escapeReturnHtml(item.product_name || "-");
            const quantity = escapeReturnHtml(item.quantity);
            const reason = escapeReturnHtml(item.reason || "-");
            const description = escapeReturnHtml(item.description || "-");
            const status = escapeReturnHtml(item.status || "-");
            const refundStatus = escapeReturnHtml(item.refund_status || "-");

            return `
                <tr>
                    <td>${id}</td>
                    <td>${orderId}</td>
                    <td>${product}</td>
                    <td>${quantity}</td>
                    <td>${reason}</td>
                    <td>${description}</td>
                    <td>${status}</td>
                    <td>${refundStatus}</td>
<td>
    ${
        item.status === "Return Requested"
        ? `
            <button
                type="button"
                class="approve-return-btn"
                data-return-id="${id}">
                Approve
            </button>

            <button
                type="button"
                class="reject-return-btn"
                data-return-id="${id}">
                Reject
            </button>
        `
        : item.status === "Approved"
        ?` 
            <button
                type="button"
                class="product-received-btn"
                data-return-id="${id}">
                Product Received
            </button>
        `
        : item.status === "Product Received"
        ? `
            <button
                type="button"
                class="refund-processed-btn"
                data-return-id="${id}">
                Refund Processed
            </button>
        `
        : "No actions available"
    }
</td>                  
                </tr>
           ` ;

        }).join("");

    } catch (error) {

        console.error("Admin return requests error:", error);

        returnsList.innerHTML = `
            <tr>
                <td colspan="9">
                    Could not load return requests.
                </td>
            </tr>
       ` ;

        if (returnsMessage) {
            returnsMessage.textContent = error.message;
        }
    }
}
// ===============================
// SEARCH AND FILTER RETURN REQUESTS
// ===============================

function filterReturnRequests() {

    const searchInput = document.getElementById("return-search");
    const statusFilter = document.getElementById("return-status-filter");
    const returnsList = document.getElementById("admin-returns-list");

    if (!searchInput || !statusFilter || !returnsList) {
        return;
    }

    const searchText = searchInput.value.toLowerCase().trim();
    const selectedStatus = statusFilter.value;

    const rows = returnsList.querySelectorAll("tr");

    rows.forEach(row => {

        const cells = row.querySelectorAll("td");

        if (cells.length < 9) {
            return;
        }

        const returnId = cells[0].textContent.toLowerCase();
        const orderId = cells[1].textContent.toLowerCase();
        const product = cells[2].textContent.toLowerCase();
        const status = cells[6].textContent.trim();

        const matchesSearch =
            returnId.includes(searchText) ||
            orderId.includes(searchText) ||
            product.includes(searchText);

        const matchesStatus =
            selectedStatus === "All" ||
            status === selectedStatus;

        row.style.display =
            matchesSearch && matchesStatus ? "" : "none";
    });
}
// Load return requests after page is ready
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
        loadReturnRequests();
    });
} else {
    loadReturnRequests();
}

// ===============================
// RETURN REQUEST ACTIONS
// ===============================

document.addEventListener("click", async function(event) {

    const button = event.target.closest(
        ".approve-return-btn, .reject-return-btn, .product-received-btn, .refund-processed-btn"
    );

    if (!button) {
        return;
    }

    const returnId = button.dataset.returnId;

    let newStatus = "";

    if (button.classList.contains("approve-return-btn")) {
        newStatus = "Approved";
    } 
    else if (button.classList.contains("reject-return-btn")) {
        newStatus = "Rejected";
    } 
    else if (button.classList.contains("product-received-btn")) {
        newStatus = "Product Received";
    } 
    else if (button.classList.contains("refund-processed-btn")) {
        newStatus = "Refund Processed";
    }

    const confirmed = confirm(
        "Are you sure you want to update Return Request #" +
        returnId + " to " + newStatus + "?"
    );

    if (!confirmed) {
        return;
    }

    button.disabled = true;

    try {

        const response = await fetch(
            "/api/admin/returns/" + returnId + "/status",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    status: newStatus
                })
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Could not update return status."
            );
        }

        alert(result.message);

        await loadReturnRequests();

    } catch (error) {

        console.error("Return action error:", error);

        alert(error.message || "Something went wrong.");

        button.disabled = false;
    }
});
// ===============================
// RETURN SEARCH AND FILTER EVENTS
// ===============================

function setupReturnFilters() {

    const searchInput = document.getElementById("return-search");
    const statusFilter = document.getElementById("return-status-filter");

    if (searchInput) {
        searchInput.addEventListener("input", filterReturnRequests);
    }

    if (statusFilter) {
        statusFilter.addEventListener("change", filterReturnRequests);
    }
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setupReturnFilters);
} else {
    setupReturnFilters();
}

// ===============================
// ADMIN COUPON MANAGEMENT
// ===============================

// Load all coupons
async function loadCoupons() {

    const couponsBody = document.getElementById("coupons-body");

    if (!couponsBody) return;

    try {

        const response = await fetch("/api/admin/coupons", {
            credentials: "same-origin"
        });

        if (response.status === 401) {
            window.location.replace("/admin-login");
            return;
        }

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Could not load coupons.");
        }

        couponsBody.replaceChildren();

        if (!result.coupons || result.coupons.length === 0) {

            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 5;
            cell.textContent = "No coupons created yet.";

            row.appendChild(cell);
            couponsBody.appendChild(row);

            return;
        }

        const today = new Date().toLocaleDateString("en-CA");

        result.coupons.forEach(function(coupon) {

            const row = document.createElement("tr");

            const values = [
                coupon.code,
                Number(coupon.discount_percentage) + "%",
                coupon.expiry_date
            ];

            values.forEach(function(value) {
                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);
            });

            const statusCell = document.createElement("td");

            if (Number(coupon.is_active) !== 1) {
                statusCell.textContent = "Inactive";
            } else if (coupon.expiry_date < today) {
                statusCell.textContent = "Expired";
            } else {
                statusCell.textContent = "Active";
            }

            row.appendChild(statusCell);

      const actionCell = document.createElement("td");

const toggleButton = document.createElement("button");

toggleButton.textContent =
    Number(coupon.is_active) === 1 ? "Deactivate" : "Activate";

toggleButton.addEventListener("click", async function() {

    try {

        const response = await fetch(
            `/api/admin/coupons/${coupon.id}/toggle`,
            {
                method: "POST",
                credentials: "same-origin"
            }
        );

        const result = await response.json();

        if (response.status === 401) {
            window.location.replace("/admin-login");
            return;
        }

        if (!response.ok) {
            alert(result.error || "Could not update coupon.");
            return;
        }

        await loadCoupons();

    } catch (error) {

        console.error("Coupon toggle error:", error);
        alert("Server connection failed.");

    }

});

actionCell.appendChild(toggleButton);
row.appendChild(actionCell);     

            couponsBody.appendChild(row);

        });

    } catch (error) {

        console.error("Load coupons error:", error);

        couponsBody.textContent = "Could not load coupons.";
    }
}


// Create new coupon
const addCouponForm = document.getElementById("add-coupon-form");

if (addCouponForm) {

    addCouponForm.addEventListener("submit", async function(event) {

        event.preventDefault();

        const code = document.getElementById("coupon-code").value.trim();
        const discount = document.getElementById("coupon-discount").value;
        const expiryDate = document.getElementById("coupon-expiry").value;

        const message = document.getElementById("coupon-message");

        if (!code || !discount || !expiryDate) {
            message.textContent = "Please fill all coupon details.";
            return;
        }

        message.textContent = "Creating coupon...";

        try {

            const response = await fetch("/api/admin/coupons", {

                method: "POST",

                credentials: "same-origin",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    code: code,
                    discount_percentage: discount,
                    expiry_date: expiryDate
                })

            });

            const result = await response.json();

            if (response.status === 401) {
                window.location.replace("/admin-login");
                return;
            }

            if (!response.ok) {
                message.textContent = result.error || "Could not create coupon.";
                return;
            }

            message.textContent = result.message;

            addCouponForm.reset();

            await loadCoupons();

        } catch (error) {

            console.error("Create coupon error:", error);


message.textContent = "Server connection failed.";

        }

    });

}


// Load coupons when Admin Dashboard opens
loadCoupons();
// ===============================
// ADMIN PAYMENT HISTORY
// ===============================

const paymentHistoryBody = document.getElementById(
    "payment-history-body"
);

const paymentStatusFilter = document.getElementById(
    "payment-status-filter"
);
const paymentSearchInput = document.getElementById(
    "payment-search"
);
let allPayments = [];

async function loadPaymentHistory() {

    if (!paymentHistoryBody) return;

    paymentHistoryBody.textContent = "Loading payments...";

    try {

        const response = await fetch("/api/admin/payments", {
            method: "GET",
            credentials: "same-origin"
        });

        if (response.status === 401 || response.status === 403) {
            paymentHistoryBody.textContent =
                "Admin access required.";
            return;
        }

        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(
                result.error || "Could not load payments."
            );
        }

        allPayments = result.payments || [];

        displayPaymentHistory();

    } catch (error) {

        console.error("Payment history error:", error);

        paymentHistoryBody.textContent =
            "Could not load payment history.";

    }
}


// Display payment records
function displayPaymentHistory() {

    if (!paymentHistoryBody) return;
// Update Payment Summary Cards

const totalPayments = allPayments.length;

const successfulPayments = allPayments.filter(
    payment => payment.status === "Paid"
);

const failedPayments = allPayments.filter(
    payment => payment.status === "Failed"
);

const successfulAmount = successfulPayments.reduce(
    (total, payment) => total + Number(payment.amount || 0),
    0
);

document.getElementById("payment-total-count").textContent =
    totalPayments;

document.getElementById("payment-success-count").textContent =
    successfulPayments.length;

document.getElementById("payment-failed-count").textContent =
    failedPayments.length;

document.getElementById("payment-success-amount").textContent =
    "₹" + (successfulAmount / 100).toFixed(2);
    const selectedStatus = paymentStatusFilter
    ? paymentStatusFilter.value
    : "All";

const searchTerm = paymentSearchInput
    ? paymentSearchInput.value.trim().toLowerCase()
    : "";

const filteredPayments = allPayments.filter(payment => {

    const matchesStatus =
        selectedStatus === "All" ||
        payment.status === selectedStatus;

    const matchesSearch =
        String(payment.razorpay_payment_id || "")
            .toLowerCase().includes(searchTerm) ||

        String(payment.order_id ?? "")
            .toLowerCase().includes(searchTerm) ||

        String(payment.razorpay_order_id || "")
            .toLowerCase().includes(searchTerm);

    return matchesStatus && matchesSearch;
});

    paymentHistoryBody.replaceChildren();

    if (filteredPayments.length === 0) {

        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 5;
        cell.textContent = "No payments found.";

        row.appendChild(cell);
        paymentHistoryBody.appendChild(row);

        return;
    }

    filteredPayments.forEach(payment => {

        const row = document.createElement("tr");

        const paymentIdCell = document.createElement("td");
        paymentIdCell.textContent =
            payment.razorpay_payment_id || "Not available";

        const orderIdCell = document.createElement("td");
        orderIdCell.textContent =
            payment.order_id ?? "Not placed";

        const amountCell = document.createElement("td");
        amountCell.textContent =
            "₹" + (Number(payment.amount) / 100).toFixed(2);

        const statusCell = document.createElement("td");
        statusCell.textContent = payment.status || "Unknown";
        statusCell.className =
            "payment-status " +
            String(payment.status || "").toLowerCase();

        const dateCell = document.createElement("td");
        dateCell.textContent = payment.created_at || "-";
// View Details Button
const actionCell = document.createElement("td");

const viewButton = document.createElement("button");
viewButton.textContent = "View Details";
viewButton.className = "view-payment-details";

viewButton.addEventListener("click", function() {
    showPaymentDetails(payment);
});

actionCell.appendChild(viewButton);
        row.appendChild(paymentIdCell);
        row.appendChild(orderIdCell);
        row.appendChild(amountCell);
        row.appendChild(statusCell);
        row.appendChild(dateCell);
        row.appendChild(actionCell);
        paymentHistoryBody.appendChild(row);

    });

}
function showPaymentDetails(payment) {

    const modal = document.getElementById(
        "payment-details-modal"
    );

    const content = document.getElementById(
        "payment-details-content"
    );

    if (!modal || !content) return;

    content.replaceChildren();

    const details = [
        ["Payment ID", payment.razorpay_payment_id || "Not available"],
        ["Razorpay Order ID", payment.razorpay_order_id || "Not available"],
        ["Internal Order ID", payment.order_id ?? "Not placed"],
        ["Amount", "₹" + (Number(payment.amount || 0) / 100).toFixed(2)],
        ["Currency", payment.currency || "INR"],
        ["Created At", payment.created_at || "Not available"],
        ["Paid At", payment.paid_at || "Not available"]
    ];

    details.forEach(([label, value]) => {

        const row = document.createElement("div");
        row.className = "payment-detail-row";

        const labelElement = document.createElement("span");
        labelElement.className = "payment-detail-label";
        labelElement.textContent = label;

        const valueElement = document.createElement("span");
        valueElement.className = "payment-detail-value";
        valueElement.textContent = value;

        row.appendChild(labelElement);
        row.appendChild(valueElement);

        content.appendChild(row);

    });

    const statusRow = document.createElement("div");
    statusRow.className = "payment-detail-row";

    const statusLabel = document.createElement("span");
    statusLabel.className = "payment-detail-label";
    statusLabel.textContent = "Payment Status";

    const statusValue = document.createElement("span");
    statusValue.className = "payment-modal-status " +
        String(payment.status || "").toLowerCase();

    statusValue.textContent = payment.status || "Unknown";

    statusRow.appendChild(statusLabel);
    statusRow.appendChild(statusValue);

    content.appendChild(statusRow);
// Print Payment Receipt Button

const receiptButton = document.createElement("button");

receiptButton.textContent = "Print Payment Receipt";
receiptButton.type = "button";
receiptButton.className = "print-payment-receipt";

if (payment.status !== "Paid") {
    receiptButton.disabled = true;
    receiptButton.title = "Receipt is available only for successful payments.";
}

receiptButton.addEventListener("click", function() {

    if (payment.status !== "Paid") {
        alert("Receipt is available only for successful payments.");
        return;
    }

    const receiptWindow = window.open("", "_blank");

    if (!receiptWindow) {
        alert("Please allow pop-ups to print the receipt.");
        return;
    }

    const amount = (
        Number(payment.amount || 0) / 100
    ).toFixed(2);

    receiptWindow.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>Payment Receipt</title>

            <style>
                body {
                    font-family: Arial, sans-serif;
                    padding: 30px;
                    color: #333;
                }

                .receipt {
                    max-width: 650px;
                    margin: auto;
                    padding: 30px;
                    border: 1px solid #ddd;
                    border-radius: 12px;
                }

                h1 {
                    text-align: center;
                    color: #1d4ed8;
                }

                .success {
                    text-align: center;
                    color: green;
                    font-weight: bold;
                    margin: 20px 0;
                }

                .detail {
                    display: flex;
                    justify-content: space-between;
                    gap: 15px;
                    padding: 12px 0;
                    border-bottom: 1px solid #eee;
                }

                .label {
                    font-weight: bold;
                }

               .footer {
    text-align: center;
    margin-top: 35px;
    padding: 20px;
    background: #f8fafc;
    border-top: 2px solid #e2e8f0;
    border-radius: 8px;
    color: #475569;
    font-size: 14px;
    line-height: 1.8;
}

.footer strong {
    display: block;
    color: #1d4ed8;
    font-size: 18px;
    margin-bottom: 8px;
}

.footer small {
    display: block;
    color: #94a3b8;
    font-size: 12px;
    margin-top: 8px;
}
                    .receipt button {
    display: block;
    width: 100%;
    margin-top: 25px;
    padding: 14px 20px;
    background: #1d4ed8;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    font-size: 15px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.3s ease;
}

.receipt button:hover {
    background: #1e40af;
}

.receipt button:active {
    transform: scale(0.98);
}

@media print {
    .receipt button {
        display: none;
    }
}

                @media print {
                    button {
                        display: none;
                    }
                }
            </style>
        </head>

        <body>

            <div class="receipt">

                <h1>Payment Receipt</h1>

                <p class="success">
                    PAYMENT SUCCESSFUL
                </p>

                <div class="detail">
                    <span class="label">Payment ID</span>
                    <span>${escapeHtml(payment.razorpay_payment_id || "N/A")}</span>
                </div>

                <div class="detail">
                    <span class="label">Razorpay Order ID</span>
                    <span>${escapeHtml(payment.razorpay_order_id || "N/A")}</span>
                </div>

                <div class="detail">
                    <span class="label">Internal Order ID</span>
                    <span>${escapeHtml(String(payment.order_id ?? "N/A"))}</span>
                </div>

                <div class="detail">
                    <span class="label">Amount</span>
                    <span>₹${amount} ${escapeHtml(payment.currency || "INR")}</span>
                </div>

                <div class="detail">
                    <span class="label">Payment Status</span>
                    <span>Paid</span>
                </div>

                <div class="detail">
                    <span class="label">Payment Date</span>
                    <span>${escapeHtml(payment.paid_at || payment.created_at || "N/A")}</span>
                </div>

             <div class="footer">
    <strong>Thank You for Your Payment!</strong>
    We truly appreciate your trust and support.
    <small>
        This is a computer-generated receipt.
        <br>
        Keep this receipt for your records.
    </small>
</div>  

                <button onclick="window.print()">
                    Print / Save as PDF
                </button>

            </div>

        </body>
        </html>
    `);


receiptWindow.document.close();

});

content.appendChild(receiptButton);
 
    modal.style.display = "flex";
}

// Payment status filter
if (paymentStatusFilter) {

    paymentStatusFilter.addEventListener("change", function() {
        displayPaymentHistory();
    });

}
// Order Details Modal Close Events

document.addEventListener("DOMContentLoaded", function () {

    const orderModal = document.getElementById(
        "order-details-modal"
    );

    const closeOrderModal = document.getElementById(
        "close-order-modal"
    );

    const orderModalBackdrop = document.getElementById(
        "order-modal-backdrop"
    );

    function closeOrderDetailsModal() {
        if (orderModal) {
            orderModal.hidden = true;
            document.body.style.overflow = "";
        }
    }

    // Close using Cross button
    if (closeOrderModal) {
        closeOrderModal.addEventListener(
            "click",
            closeOrderDetailsModal
        );
    }

    // Close by clicking outside the white box
    if (orderModalBackdrop) {
        orderModalBackdrop.addEventListener(
            "click",
            closeOrderDetailsModal
        );
    }

});
// Payment Modal Close Events
document.addEventListener("DOMContentLoaded", function() {

    const paymentModal = document.getElementById(
        "payment-details-modal"
    );

    const closePaymentModal = document.getElementById(
        "close-payment-modal"
    );

    // Close using X button
    if (closePaymentModal && paymentModal) {

        closePaymentModal.addEventListener("click", function() {
            paymentModal.style.display = "none";
        });

    }

    // Close by clicking outside modal content
    if (paymentModal) {

        paymentModal.addEventListener("click", function(event) {

            if (event.target === paymentModal) {
                paymentModal.style.display = "none";
            }

        });

    }

    // Close modal using Escape key
    document.addEventListener("keydown", function(event) {

        if (event.key === "Escape" && paymentModal) {

            if (paymentModal.style.display === "flex") {
                paymentModal.style.display = "none";
            }

        }

    });

});

// Payment search
if (paymentSearchInput) {

    paymentSearchInput.addEventListener("input", function() {
        displayPaymentHistory();
    });

}
// Load payment history when Admin Dashboard opens
loadPaymentHistory();
// Export Payment History to CSV
const exportPaymentButton = document.getElementById(
    "export-payment-csv"
);

if (exportPaymentButton) {

    exportPaymentButton.addEventListener("click", function() {

        if (allPayments.length === 0) {
            alert("No payment records available to export.");
            return;
        }

        const headers = [
            "Payment ID",
            "Razorpay Order ID",
            "Order ID",
            "Amount",
            "Currency",
            "Status",
            "Created At",
            "Paid At"
        ];

        const rows = allPayments.map(payment => [
            payment.razorpay_payment_id || "Not available",
            payment.razorpay_order_id || "",
            payment.order_id ?? "Not placed",
            (Number(payment.amount || 0) / 100).toFixed(2),
            payment.currency || "INR",
            payment.status || "",
            payment.created_at || "",
            payment.paid_at || ""
        ]);

        const csvContent = [
            headers,
            ...rows
        ].map(row =>
            row.map(value =>
                '"' + String(value).replace(/"/g, '""') + '"'
            ).join(",")
        ).join("\n");

        const blob = new Blob(
            ["\uFEFF" + csvContent],
            { type: "text/csv;charset=utf-8;" }
        );

        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");

        link.href = url;
        link.download = "payment-history.csv";

        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);

        URL.revokeObjectURL(url);

    });

}