alert("Order Details JavaScript is working!");
document.addEventListener("DOMContentLoaded", async function () {
    const params = new URLSearchParams(window.location.search);
    const orderId = params.get("id");

    const message = document.getElementById("order-details-message");
    const content = document.getElementById("order-details-content");

    if (!orderId || !/^\d+$/.test(orderId)) {
        message.textContent = "Invalid order ID.";
        return;
    }

    try {
        const response = await fetch("/api/orders", {
            credentials: "same-origin"
        });

        if (!response.ok) {
            throw new Error("Could not load orders.");
        }

        const orders = await response.json();
        const order = orders.find(function (item) {
            return String(item.id) === orderId;
        });
console.log("Order ID:", orderId, "Orders:", orders, "Found:", order);
        if (!order) {
            message.textContent = "Order not found.";
            return;
        }

        document.getElementById("detail-order-id").textContent = order.id;
        document.getElementById("detail-name").textContent = order.customer_name || "";
        document.getElementById("detail-email").textContent = order.email || "";
        document.getElementById("detail-phone").textContent = order.phone || "";
        document.getElementById("detail-address").textContent = order.address || "";

        const productsContainer = document.getElementById("detail-products");
        productsContainer.replaceChildren();

        const products = Array.isArray(order.products) ? order.products : [];

        if (products.length === 0) {
            productsContainer.textContent = "No product details available.";
        } else {
            products.forEach(function (product) {
                const item = document.createElement("p");
                const name = product.name || product.title || "Product";
                const quantity = Number(product.quantity || 1);
                const price = Number(product.price || 0);

                item.textContent =
                    name + " — Qty: " + quantity +
                    " — Price: ₹" + price.toLocaleString("en-IN");

                productsContainer.appendChild(item);
            });
        }

        document.getElementById("detail-total").textContent =
            Number(order.total || 0).toLocaleString("en-IN", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            });

        document.getElementById("detail-status").textContent =
            order.status || "Pending";

        document.getElementById("detail-date").textContent =
            order.created_at || "";

        message.hidden = true;
        content.hidden = false;

    } catch (error) {
        console.error("Order details error:", error);
        message.textContent = "Could not load order details. Please try again.";
    }
});