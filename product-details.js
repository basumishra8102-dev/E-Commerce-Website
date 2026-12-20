async function loadProductDetails() {
    const container = document.getElementById("product-details");

    const parts = window.location.pathname.split("/");
    const productId = parts[parts.length - 1];

    if (!productId || !/^\d+$/.test(productId)) {
        container.textContent = "Invalid product ID.";
        return;
    }

    try {
        const response = await fetch("/api/store-products");

        if (!response.ok) {
            throw new Error("Could not load products.");
        }

        const products = await response.json();

        const product = products.find(function(item) {
            return Number(item.id) === Number(productId);
        });

        if (!product) {
            container.textContent = "Product not found.";
            return;
        }
        // Track Product View Event
trackAnalyticsEvent("product_view", product.id);
        // Save Recently Viewed Products
let recentlyViewed = JSON.parse(
    localStorage.getItem("recentlyViewed") || "[]"
);

// Remove duplicate product
recentlyViewed = recentlyViewed.filter(function(item) {
    return Number(item.id) !== Number(product.id);
});

// Add current product at the beginning
recentlyViewed.unshift({
    id: product.id,
    name: product.name,
    price: product.price,
    image_url: product.image_url
});

// Keep only the latest 5 products
recentlyViewed = recentlyViewed.slice(0, 5);

// Save in localStorage
localStorage.setItem(
    "recentlyViewed",
    JSON.stringify(recentlyViewed)
);

        container.replaceChildren();

        const image = document.createElement("img");
        image.src = product.image_url || "https://placehold.co/400x300/png?text=Product";
        image.alt = product.name;
        image.style.width = "100%";
        image.style.maxWidth = "400px";
        image.style.height = "300px";
        image.style.objectFit = "contain";

        image.onerror = function() {
            image.onerror = null;
            image.src = "https://placehold.co/400x300/png?text=No+Image";
        };

        const title = document.createElement("h2");
        title.textContent = product.name;

        const price = document.createElement("h3");
        price.textContent =
            "Price: ₹" + Number(product.price).toLocaleString("en-IN");

        const description = document.createElement("p");
        description.textContent =
            product.description || "No description available.";

        const stock = document.createElement("p");
        stock.textContent = "Stock available: " + product.stock;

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
        if (typeof addToCart === "function") {
         addToCart(
    product.id,
    product.name,
    Number(product.price)
);   
            
        }
    });
}

        container.appendChild(image);
        container.appendChild(title);
        container.appendChild(price);
        container.appendChild(description);
        container.appendChild(stock);
        container.appendChild(button);
        
loadProductReviews(product.id);
loadRelatedProducts(product.id, products);

    } catch (error) {
        console.error("Product details error:", error);
        container.textContent = "Could not load product details.";
    }
}

document.addEventListener("DOMContentLoaded", loadProductDetails);
//  Load Product Reviews and Rating Summary
async function loadProductReviews(productId) {
    const container = document.getElementById("product-reviews-list");
    const summaryContainer = document.getElementById("product-rating-summary");

    try {
        const response = await fetch(
            `/api/products/${productId}/reviews`
        );

        const result = await response.json();

        if (!response.ok) {
            container.textContent = "Unable to load reviews.";
            return;
        }

        // Display Average Rating
        summaryContainer.replaceChildren();

        const average = document.createElement("h3");
        average.textContent =
            "⭐ " + result.average_rating + " / 5";

        const total = document.createElement("p");
        total.textContent =
            "Based on " + result.total_reviews + " customer reviews";

        summaryContainer.appendChild(average);
        summaryContainer.appendChild(total);

        // Display Individual Reviews
        container.replaceChildren();

        if (result.reviews.length === 0) {
        container.textContent =
    "No reviews yet. Be the first to review!";
  
            return;
        }

        result.reviews.forEach(function(item) {
            const card = document.createElement("div");

            const name = document.createElement("h4");
            name.textContent = item.customer_name;

            const rating = document.createElement("p");
            rating.textContent =
                "⭐".repeat(item.rating) +
                " (" + item.rating + "/5)";

            const review = document.createElement("p");
            review.textContent = item.review;

            const date = document.createElement("small");
            date.textContent = item.created_at;

            card.appendChild(name);
            card.appendChild(rating);
            card.appendChild(review);
            card.appendChild(date);

            card.style.border = "1px solid #ddd";
            card.style.padding = "12px";
            card.style.marginBottom = "10px";
            card.style.borderRadius = "8px";

            container.appendChild(card);
        });

    } catch (error) {
        console.error("Reviews loading error:", error);
        container.textContent = "Could not load reviews.";
    }
}
// Submit Product Review
document.getElementById("product-review-form").addEventListener("submit", async function(event) {
    event.preventDefault();

    const parts = window.location.pathname.split("/");
    const productId = parts[parts.length - 1];

    const rating = Number(document.getElementById("review-rating").value);
    const review = document.getElementById("review-text").value.trim();
    const message = document.getElementById("review-message");

    message.textContent = "Submitting review...";

    try {
        const response = await fetch(`/api/products/${productId}/reviews`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                rating: rating,
                review: review
            })
        });

        const result = await response.json();

        message.textContent = result.message || result.error;

        if (response.ok) {
            document.getElementById("product-review-form").reset();
            loadProductReviews(productId);
        }

    } catch (error) {
        console.error("Review submission error:", error);
        message.textContent = "Could not submit review. Please try again.";
    }
});
function loadRelatedProducts(currentProductId, allProducts) {
    const container = document.getElementById("related-products");

    if (!container) {
        return;
    }

    container.replaceChildren();

    // Exclude current product
    const currentProduct = allProducts.find(
        product => Number(product.id) === Number(currentProductId)
    );

    if (!currentProduct) {
        container.textContent = "No related products available.";
        return;
    }

    // Find products with similar prices
    const relatedProducts = allProducts
        .filter(product =>
            Number(product.id) !== Number(currentProductId) &&
            Number(product.stock) > 0
        )
        .sort((a, b) => {
            const priceDifferenceA = Math.abs(
                Number(a.price) - Number(currentProduct.price)
            );

            const priceDifferenceB = Math.abs(
                Number(b.price) - Number(currentProduct.price)
            );

            return priceDifferenceA - priceDifferenceB;
        })
        .slice(0, 4);

    if (relatedProducts.length === 0) {
        container.textContent = "No related products available.";
        return;
    }

    relatedProducts.forEach(function(product) {
        const card = document.createElement("div");
        card.className = "product";

        const image = document.createElement("img");
        image.src = product.image_url ||
            "https://placehold.co/400x300/png?text=Product";
        image.alt = product.name;
        image.style.width = "100%";
        image.style.maxWidth = "250px";
        image.style.height = "180px";
        image.style.objectFit = "contain";

        image.onerror = function() {
            image.onerror = null;
            image.src = "https://placehold.co/400x300/png?text=No+Image";
        };

        const title = document.createElement("h3");
        title.textContent = product.name;

        const price = document.createElement("p");
        price.textContent =
            "Price: ₹" +
            Number(product.price).toLocaleString("en-IN");

        const button = document.createElement("button");
        button.textContent = "View Product";
        button.type = "button";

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