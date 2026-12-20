let cart = JSON.parse(localStorage.getItem("cart")) || [];
// Sales Conversion Funnel: Visitor Tracking

let visitorId = localStorage.getItem("analytics_visitor_id");

if (!visitorId) {
    visitorId = "visitor_" + crypto.randomUUID();
    localStorage.setItem("analytics_visitor_id", visitorId);
}

let analyticsSessionId = sessionStorage.getItem("analytics_session_id");

if (!analyticsSessionId) {
    analyticsSessionId = "session_" + crypto.randomUUID();
    sessionStorage.setItem("analytics_session_id", analyticsSessionId);
}

async function trackAnalyticsEvent(eventType, productId = null) {
    try {
        await fetch("/api/analytics/track", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                visitor_id: visitorId,
                session_id: analyticsSessionId,
                event_type: eventType,
                product_id: productId
            })
        });
    } catch (error) {
        console.error("Analytics tracking error:", error);
    }
}
// Save Customer Cart to Database
async function saveAbandonedCart() {
    try {
        const currentCart =
            JSON.parse(localStorage.getItem("cart")) || [];

        const response = await fetch("/api/save-abandoned-cart", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                cart: currentCart
            })
        });

        // Guest customers are not saved yet.
        if (response.status === 401) {
            return;
        }

        if (!response.ok) {
            console.error("Unable to save abandoned cart.");
        }

    } catch (error) {
        console.error("Abandoned Cart Save Error:", error);
    }
}
function addToCart(id, name, price) {
    let existingProduct = cart.find(function(product) {
        return Number(product.id) === Number(id);
    });

    if (existingProduct) {
        existingProduct.quantity += 1;
    } else {
        cart.push({
            id: Number(id),
            name: name,
            price: Number(price),
            quantity: 1
        });
    }

localStorage.setItem("cart", JSON.stringify(cart));
saveAbandonedCart();
// Track Add to Cart Event
trackAnalyticsEvent("add_to_cart", id);

    alert(name + " added to cart!");
}
function displayCart() {
    let cartItems = document.getElementById("cart-items");
    let cartTotal = document.getElementById("cart-total");

    if (!cartItems || !cartTotal) {
        return;
    }

    cart = JSON.parse(localStorage.getItem("cart")) || [];

    cartItems.innerHTML = "";
    let total = 0;

    cart.forEach(function(product) {
        let price = Number(product.price) || 0;
        let quantity = Number(product.quantity) || 1;

        total += price * quantity;

        let item = document.createElement("div");
        item.className = "cart-item";
item.innerHTML =
    "<h3>" + product.name + "</h3>" +
    "<p>Price: ₹" + price + "</p>" +
    "<p>Quantity: " + quantity + "</p>" +
    "<p>Subtotal: ₹" + (price * quantity) + "</p>" +
    '<button onclick="updateQuantity(\'' + product.name + '\', -1)">−</button> ' +
    '<button onclick="updateQuantity(\'' + product.name + '\', 1)">+</button> ' +
    '<button onclick="removeFromCart(\'' + product.name + '\')">Remove</button>';

        cartItems.appendChild(item);
    });

    cartTotal.textContent = total;
}
function updateQuantity(name, change) {
    cart = JSON.parse(localStorage.getItem("cart")) || [];

    let product = cart.find(function(item) {
        return item.name === name;
    });

    if (product) {
        product.quantity += change;

        if (product.quantity <= 0) {
            cart = cart.filter(function(item) {
                return item.name !== name;
            });
        }
    }

    localStorage.setItem("cart", JSON.stringify(cart));
    saveAbandonedCart();
    displayCart();
}

function removeFromCart(name) {
    cart = JSON.parse(localStorage.getItem("cart")) || [];

    cart = cart.filter(function(item) {
        return item.name !== name;
    });

    localStorage.setItem("cart", JSON.stringify(cart));
    saveAbandonedCart();
    displayCart();
}
// Apply Coupon
let appliedCouponCode = "";

const applyCouponButton = document.getElementById("apply-coupon");

if (applyCouponButton) {
    applyCouponButton.addEventListener("click", async function() {

        const couponCode = document.getElementById("coupon-code").value.trim();
        const couponMessage = document.getElementById("coupon-message");
        const discountSummary = document.getElementById("discount-summary");

        const cartItems = JSON.parse(localStorage.getItem("cart")) || [];

        if (!couponCode) {
            couponMessage.textContent = "Please enter a coupon code.";
            return;
        }

        if (cartItems.length === 0) {
            couponMessage.textContent = "Your cart is empty.";
            return;
        }

        couponMessage.textContent = "Checking coupon...";
        discountSummary.style.display = "none";
        appliedCouponCode = "";

        try {
            const response = await fetch("/api/apply-coupon", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    coupon_code: couponCode,
                    products: cartItems
                })
            });

            const result = await response.json();

            if (!response.ok) {
                couponMessage.textContent =
                    result.error || "Coupon could not be applied.";
                return;
            }

            appliedCouponCode = result.coupon_code;

            document.getElementById("coupon-discount").textContent =
                "₹" + Number(result.discount).toFixed(2);

            document.getElementById("coupon-final-total").textContent =
                "₹" + Number(result.final_total).toFixed(2);

            discountSummary.style.display = "block";
            couponMessage.textContent = result.message;

        } catch (error) {
            console.error("Coupon error:", error);
            couponMessage.textContent = "Could not apply coupon.";
        }
    });
}
const checkoutForm = document.getElementById("checkout-form");

if (checkoutForm) {
    checkoutForm.addEventListener("submit", async function(event) {
        event.preventDefault();

        const name = document.getElementById("name").value.trim();
        const email = document.getElementById("email").value.trim();
        const phone = document.getElementById("phone").value.trim();
        const address = document.getElementById("address").value.trim();

        const message = document.getElementById("checkout-message");
        const cartItems = JSON.parse(localStorage.getItem("cart")) || [];

        if (!name || !phone || !address) {
            message.textContent = "Please fill all details.";
            return;
        }

        if (cartItems.length === 0) {
            message.textContent = "Your cart is empty!";
            return;
        }

        if (typeof window.Razorpay === "undefined") {
            message.textContent = "Payment gateway could not load.";
            return;
        }
// Track Checkout Started Event
trackAnalyticsEvent("checkout_started");
        message.textContent = "Creating payment order...";

        try {
            const response = await fetch("/api/create-payment-order", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    name,
                    email,
                    phone,
                    address,
                    products: cartItems,
                    coupon_code: appliedCouponCode
                })
            });

            const result = await response.json();

            if (!response.ok) {
                message.textContent =
                    result.error || "Could not create payment order.";
                return;
            }
let paymentFailureHandled = false;
            const options = {
                key: result.key_id,
                amount: result.amount,
                currency: result.currency,
                name: "My E-Commerce Store",
                description: "Order Payment",
                order_id: result.razorpay_order_id,

                prefill: {
                    name: name,
                    email: email,
                    contact: phone
                },

                theme: {
                    color: "#3399cc"
                },

                handler: async function(paymentResponse) {
                    message.textContent = "Verifying payment...";

                    try {
                        const verifyResponse = await fetch(
                            "/api/verify-payment",
                            {
                                method: "POST",
                                headers: {
                                    "Content-Type": "application/json"
                                },
             body: JSON.stringify({
    razorpay_payment_id:
        paymentResponse.razorpay_payment_id,

    razorpay_order_id:
        paymentResponse.razorpay_order_id,

    razorpay_signature:
        paymentResponse.razorpay_signature,

    visitor_id: visitorId,
    session_id: analyticsSessionId
})
                            }
                        );

                        const verifyResult = await verifyResponse.json();

                        if (!verifyResponse.ok) {
                            message.textContent =
                                verifyResult.error ||
                                "Payment verification failed. Please contact support.";
                            return;
                        }

                        localStorage.removeItem("cart");
                        window.location.href = "/order-success";
} catch (error) {
                        console.error("Payment verification error:", error);
                        message.textContent =
                            "Payment verification could not be completed. Please contact support.";
                    }
                },

              modal: {
    ondismiss: function() {
        if (!paymentFailureHandled) {
            message.textContent =
                "Payment window closed. Your order has not been placed.";
        }
    }
}
            };

            const razorpay = new Razorpay(options);

           razorpay.on("payment.failed", async function(paymentError) {
            paymentFailureHandled = true;
console.log(
    "FULL PAYMENT ERROR:",
    JSON.stringify(paymentError, null, 2)
);

    message.textContent = "Payment failed. Updating payment status...";

    try {
        const paymentId = paymentError.error.metadata?.payment_id;
        const orderId = paymentError.error.metadata?.order_id;

        if (!paymentId || !orderId) {
            message.textContent =
                "Payment failed. Payment status could not be updated.";
            return;
        }

        const response = await fetch("/api/mark-payment-failed", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                razorpay_payment_id: paymentId,
                razorpay_order_id: orderId
            })
        });

        const result = await response.json();

        if (!response.ok) {
            message.textContent =
                result.error || "Payment failed. Status update unsuccessful.";
            return;
        }

        message.textContent = "Payment failed. No order has been placed.";

    } catch (error) {
        console.error("Failed payment update error:", error);
        message.textContent =
            "Payment failed. Could not update payment status.";
    }
});   
            razorpay.open();

        } catch (error) {
            console.error("Checkout error:", error);
            message.textContent =
                "Could not start payment. Please try again.";
        }
    });
}
let allStoreProducts = [];

async function loadDatabaseProducts() {
    const container = document.getElementById("products-container");

    if (!container) {
        return;
    }

    try {
        const response = await fetch("/api/store-products");

        if (!response.ok) {
            throw new Error("Products load nahi ho paaye.");
        }

        allStoreProducts = await response.json();

        const searchInput = document.getElementById("search-input");
        const priceFilter = document.getElementById("price-filter");

        if (searchInput) {
            searchInput.oninput = renderFilteredProducts;
        }

        if (priceFilter) {
            priceFilter.onchange = renderFilteredProducts;
        }

        renderFilteredProducts();

    } catch (error) {
        console.error("Products loading error:", error);
        container.textContent = "Products load nahi ho paaye.";
    }
}


// Search and Price Sorting
function renderFilteredProducts() {
    const container = document.getElementById("products-container");

    if (!container) {
        return;
    }

    const searchInput = document.getElementById("search-input");
    const priceFilter = document.getElementById("price-filter");

    const searchText = searchInput
        ? searchInput.value.toLowerCase().trim()
        : "";

    const sortValue = priceFilter ? priceFilter.value : "";

    let filteredProducts = allStoreProducts.filter(function(product) {
        return product.name.toLowerCase().includes(searchText);
    });

    // Price Sorting
    if (sortValue === "low-high") {
        filteredProducts.sort(
            (a, b) => Number(a.price) - Number(b.price)
        );
    } else if (sortValue === "high-low") {
        filteredProducts.sort(
            (a, b) => Number(b.price) - Number(a.price)
        );
    }

    container.innerHTML = "";

    if (filteredProducts.length === 0) {
        container.textContent = "No products found.";
        return;
    }

    filteredProducts.forEach(function(product) {
        const card = document.createElement("div");
        card.className = "product";

        // Product Image
        const image = document.createElement("img");
        image.src = product.image_url || "https://placehold.co/400x300/png?text=Product";
        image.alt = product.name;
        image.style.width = "100%";
        image.style.maxWidth = "300px";
        image.style.height = "200px";
        image.style.objectFit = "contain";

        image.onerror = function() {
            image.onerror = null;
            image.src = "https://placehold.co/400x300/png?text=No+Image";
        };

        // Product Name
        const title = document.createElement("h3");
        title.textContent = product.name;

        // Product Price
        const price = document.createElement("p");
        price.textContent =
            "Price: ₹" + Number(product.price).toLocaleString("en-IN");

        // View Details Button
        const detailsButton = document.createElement("button");
        detailsButton.textContent = "View Details";
        detailsButton.type = "button";
        detailsButton.style.backgroundColor = "#16a34a";
        detailsButton.style.marginBottom = "8px";

        detailsButton.addEventListener("click", function() {
            window.location.href = "/product/" + product.id;
        });

        // Add to Cart Button
        const button = document.createElement("button");
        button.type = "button";

        const stockQuantity = Number(product.stock) || 0;

        if (stockQuantity <= 0) {
            button.textContent = "Out of Stock";
            button.disabled = true;
            button.style.backgroundColor = "#9ca3af";
            button.style.cursor = "not-allowed";
        } else {
            button.textContent = "Add to Cart";

            button.addEventListener("click", function() {
                addToCart(
                    product.id,
                    product.name,
                    Number(product.price)
                );
            });
        }


// Wishlist Button
        const wishlistButton = document.createElement("button");
        wishlistButton.type = "button";
        wishlistButton.textContent = "❤️ Add to Wishlist";
        wishlistButton.style.backgroundColor = "#db2777";
        wishlistButton.style.color = "#ffffff";
        wishlistButton.style.marginBottom = "8px";

        wishlistButton.addEventListener("click", function() {
            addToWishlist(product.id);
        });

        // Compare Button
        const compareButton = document.createElement("button");
        compareButton.type = "button";
        compareButton.textContent = "⚖️ Add to Compare";
        compareButton.style.backgroundColor = "#7c3aed";
        compareButton.style.color = "#ffffff";
        compareButton.style.marginBottom = "8px";

        compareButton.addEventListener("click", function() {
            let compareProducts = JSON.parse(
                localStorage.getItem("compareProducts") || "[]"
            );

            const alreadyAdded = compareProducts.some(
                item => item.id === product.id
            );

            if (alreadyAdded) {
                alert("Product already added for comparison!");
                return;
            }

            if (compareProducts.length >= 4) {
                alert("You can compare maximum 4 products!");
                return;
            }

            compareProducts.push(product);

            localStorage.setItem(
                "compareProducts",
                JSON.stringify(compareProducts)
            );

            updateCompareCount();

            alert("Product added for comparison!");
        });

        // Add buttons and details to card
        card.appendChild(image);
        card.appendChild(title);
        card.appendChild(price);
        card.appendChild(detailsButton);
        card.appendChild(wishlistButton);
        card.appendChild(compareButton);
        card.appendChild(button);

        container.appendChild(card);
    });
}

document.addEventListener("DOMContentLoaded", loadDatabaseProducts);
// Display Recently Viewed Products on Home Page
function loadRecentlyViewedProducts() {
    const container = document.getElementById(
        "recently-viewed-products"
    );

    if (!container) {
        return;
    }

    const recentlyViewed = JSON.parse(
        localStorage.getItem("recentlyViewed") || "[]"
    );

    container.replaceChildren();

    if (recentlyViewed.length === 0) {
        container.textContent = "No recently viewed products yet.";
        return;
    }

    recentlyViewed.forEach(function(product) {
        const card = document.createElement("div");
        card.className = "product";

        const image = document.createElement("img");
        image.src = product.image_url ||
            "https://placehold.co/400x300/png?text=Product";
        image.alt = product.name;

        image.onerror = function() {
            image.onerror = null;
            image.src = "https://placehold.co/400x300/png?text=No+Image";
        };

        const title = document.createElement("h3");
        title.textContent = product.name;

        const price = document.createElement("p");
        price.textContent = "Price: ₹" +
            Number(product.price).toLocaleString("en-IN");

        const button = document.createElement("button");
        button.type = "button";
        button.textContent = "View Product";

        button.addEventListener("click", function() {
            window.location.href = "/product/" + product.id;
        });

        card.appendChild(image);
        card.appendChild(title);
        card.appendChild(price);
        card.appendChild(button);

        container.appendChild(card);
    });
}

// Load Recently Viewed Products
loadRecentlyViewedProducts();