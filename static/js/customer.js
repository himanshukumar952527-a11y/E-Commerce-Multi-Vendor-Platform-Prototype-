
/* 
 * MarketHub - Customer Module
 * Vanilla JavaScript
 * Every action communicates with the Flask backend.
 */

(function () {

    const B = "/customer";

    const $ = (s, r = document) => r.querySelector(s);
    const $$ = (s, r = document) => [...r.querySelectorAll(s)];

    const esc = s =>
        String(s ?? "").replace(/[&<>"']/g, c => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        }[c]));

    const inr = n =>
        "₹" + Number(n).toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });


    /* ---------- API ---------- */

    async function api(url, data = {}) {

        try {

            const res = await fetch(B + url, {
                method: "POST",
                credentials: "same-origin",

                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": $('meta[name="csrf-token"]').content
                },

                body: JSON.stringify(data)
            });

            let j = {};

            try {
                j = await res.json();
            } catch (e) {
                /* Non-JSON response */
            }

            if (j.redirect && res.status === 401) {
                location.href = j.redirect;
                return j;
            }

            if (j.ok === undefined) {
                j = {
                    ok: false,
                    message: "Something went wrong. Please try again."
                };
            }

            return j;

        } catch (e) {

            return {
                ok: false,
                message: "Network error. Check your connection and retry."
            };

        }

    }


    /* ---------- Toast Notifications ---------- */

    function toast(msg, type = "info") {

        let box = $(".toasts");

        if (!box) {

            box = document.createElement("div");
            box.className = "toasts";
            box.setAttribute("aria-live", "polite");

            document.body.appendChild(box);

        }

        const t = document.createElement("div");

        t.className = "toast " + type;
        t.textContent = msg;

        box.appendChild(t);

        setTimeout(() => {

            t.classList.add("out");

            setTimeout(() => t.remove(), 300);

        }, 3500);

    }

    const toastLater = (msg, type = "success") => {

        sessionStorage.setItem(
            "mh_toast",
            JSON.stringify({ msg, type })
        );

    };

    const reloadWith = (msg, type) => {

        toastLater(msg, type);
        location.reload();

    };


    /* ---------- Modal System ---------- */

    function openModal({
        title,
        html,
        actions = [],
        wide = false,
        dismissible = true
    }) {

        const bg = document.createElement("div");

        bg.className = "modal-bg";

        bg.innerHTML = `
            <div class="modal ${wide ? "wide" : ""}"
                 role="dialog"
                 aria-modal="true"
                 aria-label="${esc(title)}">

                <div class="modal-h">

                    <h2>${esc(title)}</h2>

                    ${dismissible
                        ? '<button class="modal-x" aria-label="Close">×</button>'
                        : ""
                    }

                </div>

                <div class="modal-b">
                    ${html}
                </div>

                <div class="modal-f"></div>

            </div>
        `;

        document.body.appendChild(bg);
        document.body.style.overflow = "hidden";

        const ctl = {

            el: bg,
            body: $(".modal-b", bg),
            foot: $(".modal-f", bg),

            close() {

                bg.remove();
                document.body.style.overflow = "";

                document.removeEventListener("keydown", onKey);

            }

        };

        const onKey = e => {

            if (e.key === "Escape" && dismissible) {
                ctl.close();
            }

        };

        document.addEventListener("keydown", onKey);

        if (dismissible) {

            $(".modal-x", bg).onclick = ctl.close;

            bg.addEventListener("mousedown", e => {

                if (e.target === bg) {
                    ctl.close();
                }

            });

        }

        actions.forEach(a => {

            const b = document.createElement("button");

            b.className = "btn " + (a.cls || "");
            b.textContent = a.label;

            b.onclick = () =>
                a.onClick
                    ? a.onClick(ctl, b)
                    : ctl.close();

            ctl.foot.appendChild(b);

        });

        const first = $("input,select,textarea", ctl.body);

        if (first) {
            setTimeout(() => first.focus(), 30);
        }

        return ctl;

    }


    function confirmBox({
        title,
        message,
        confirmText = "Confirm",
        danger = false,
        extra = ""
    }) {

        return new Promise(resolve => {

            openModal({

                title,

                html: `
                    <p style="margin:0 0 10px">
                        ${message}
                    </p>
                    ${extra}
                `,

                actions: [

                    {
                        label: "Cancel",
                        cls: "outline",

                        onClick: c => {
                            c.close();
                            resolve(null);
                        }
                    },

                    {
                        label: confirmText,
                        cls: danger ? "danger" : "",

                        onClick: c => {

                            const v = $("[data-confirm-input]", c.el);
                            const val = v ? v.value : true;

                            c.close();
                            resolve(val);

                        }
                    }

                ]

            });

        });

    }


    /* ---------- Helper Functions ---------- */

    function setCartCount(n) {

        $$("[data-cart-count]").forEach(e => {

            e.textContent = n;
            e.dataset.n = n;

        });

    }


    async function act(url, data, okMsg, { reload = true, btn } = {}) {

        if (btn) {
            btn.disabled = true;
        }

        const j = await api(url, data);

        if (btn) {
            btn.disabled = false;
        }

        if (!j.ok) {

            toast(j.message, "error");
            return j;

        }

        if (reload) {

            reloadWith(okMsg || j.message);

        } else {

            toast(okMsg || j.message, "success");

        }

        return j;

    }


    /* ---------- Click Actions ---------- */

    document.addEventListener("click", async e => {

        const b = e.target.closest("[data-action]");

        if (!b) return;

        const a = b.dataset.action;


        /* Toggle Navigation */

        if (a === "toggle-nav") {

            $(".sidebar")?.classList.toggle("open");
            return;

        }


        /* Add to Cart / Buy Now */

        if (a === "add-cart" || a === "buy-now") {

            e.preventDefault();

            const qEl = b.dataset.qty
                ? $(b.dataset.qty)
                : null;

            const vEl = b.dataset.variantInput
                ? $(b.dataset.variantInput)
                : null;

            const j = await act(
                "/cart/add",
                {
                    variant_id: vEl
                        ? vEl.value
                        : b.dataset.variantId,

                    quantity: qEl
                        ? qEl.value
                        : 1
                },
                null,
                {
                    reload: false,
                    btn: b
                }
            );

            if (j.ok) {

                setCartCount(j.cart_count);

                if (a === "buy-now") {
                    location.href = B + "/checkout";
                }

            }

            return;

        }


        /* Wishlist Toggle */

        if (a === "wishlist-toggle") {

            e.preventDefault();

            const j = await act(
                "/wishlist/toggle",
                {
                    product_id: b.dataset.productId
                },
                null,
                {
                    reload: false,
                    btn: b
                }
            );

            if (j.ok) {

                $$(
                    `[data-action="wishlist-toggle"][data-product-id="${b.dataset.productId}"]`
                ).forEach(x => {

                    x.classList.toggle(
                        "active",
                        j.in_wishlist
                    );

                });

            }

            return;

        }


        /* Remove from Wishlist */

        if (a === "wishlist-remove") {

            const ok = await confirmBox({

                title: "Remove from wishlist?",

                message: `
                    Remove <b>${esc(b.dataset.name)}</b>
                    from your wishlist?
                `,

                confirmText: "Remove",
                danger: true

            });

            if (ok) {

                await act(
                    "/wishlist/remove",
                    {
                        product_id: b.dataset.productId
                    },
                    "Removed from wishlist."
                );

            }

            return;

        }


        /* Move Wishlist Item to Cart */

        if (a === "wishlist-move") {

            await act(
                "/wishlist/move-to-cart",
                {
                    product_id: b.dataset.productId
                },
                "Moved to your cart.",
                {
                    btn: b
                }
            );

            return;

        }


        /* Cart Quantity Update */

        if (a === "cart-step") {

            const input = $(
                `input[data-variant="${b.dataset.variantId}"]`
            );

            const n = Math.max(
                1,
                Number(input.value) + Number(b.dataset.delta)
            );

            const j = await act(
                "/cart/update",
                {
                    variant_id: b.dataset.variantId,
                    quantity: n
                },
                "Cart updated.",
                {
                    btn: b
                }
            );

            if (!j.ok) {
                setTimeout(() => location.reload(), 900);
            }

            return;

        }


        /* Remove Cart Item */

        if (a === "cart-remove") {

            const ok = await confirmBox({

                title: "Remove item?",

                message: `
                    Remove <b>${esc(b.dataset.name)}</b>
                    from your cart?
                `,

                confirmText: "Remove",
                danger: true

            });

            if (ok) {

                await act(
                    "/cart/remove",
                    {
                        variant_id: b.dataset.variantId
                    },
                    "Item removed."
                );

            }

            return;

        }


        /* Clear Cart */

        if (a === "cart-clear") {

            const ok = await confirmBox({

                title: "Clear your cart?",

                message: "All items will be removed from your cart.",

                confirmText: "Clear cart",
                danger: true

            });

            if (ok) {

                await act(
                    "/cart/clear",
                    {},
                    "Cart cleared."
                );

            }

            return;

        }


        /* Notifications */

        if (a === "notif-read") {

            const j = await api(
                `/notifications/${b.dataset.id}/read`
            );

            if (j.ok) {
                location.reload();
            }

            return;

        }

        if (a === "notif-read-all") {

            await act(
                "/notifications/read-all",
                {},
                "All notifications marked as read."
            );

            return;

        }


        /* Cancel Order */

        if (a === "order-cancel") {

            const reasons = [
                "Ordered by mistake",
                "Found a better price",
                "Delivery is too slow",
                "Want to change the address or items",
                "Other"
            ];

            const extra = `
                <div class="field">

                    <label>Reason for cancelling</label>

                    <select class="input" data-confirm-input>

                        ${reasons.map(r =>
                            `<option>${esc(r)}</option>`
                        ).join("")}

                    </select>

                </div>
            `;

            const reason = await confirmBox({

                title: "Cancel this shipment?",

                message: `
                    You are cancelling
                    <b>${esc(b.dataset.sub)}</b>.
                    Paid amounts are refunded to the original
                    payment method.
                `,

                confirmText: "Yes, cancel shipment",
                danger: true,
                extra

            });

            if (reason) {

                await act(
                    `/orders/${b.dataset.order}/cancel`,
                    {
                        sub_order_id: b.dataset.subId,
                        reason
                    },
                    null
                );

            }

            return;

        }


        /* Address Actions */

        if (a === "address-new" || a === "address-edit") {

            openAddressModal(
                a === "address-edit"
                    ? JSON.parse(b.dataset.address)
                    : null
            );

            return;

        }

        if (a === "address-default") {

            await act(
                `/addresses/${b.dataset.id}/default`,
                {},
                "Default address changed.",
                {
                    btn: b
                }
            );

            return;

        }

        if (a === "address-delete") {

            const ok = await confirmBox({

                title: "Delete address?",

                message: `
                    This saved address will be removed.
                    Past orders are not affected.
                `,

                confirmText: "Delete",
                danger: true

            });

            if (ok) {

                await act(
                    `/addresses/${b.dataset.id}/delete`,
                    {},
                    "Address deleted."
                );

            }

            return;

        }


        /* Product Page - Variant Selection */

        if (a === "pick-variant") {

            $$(".vopt").forEach(x =>
                x.classList.remove("on")
            );

            b.classList.add("on");

            const d = b.dataset;

            $("#variantId").value = d.id;
            $("#pdPrice").textContent = inr(d.price);

            $("#pdMrp").textContent =
                Number(d.mrp) > Number(d.price)
                    ? inr(d.mrp)
                    : "";

            const stock = Number(d.stock);
            const st = $("#pdStock");

            st.className =
                "pill " +
                (
                    stock === 0
                        ? "bad"
                        : stock <= 5
                            ? "warn"
                            : "ok"
                );

            st.textContent =
                stock === 0
                    ? "Out of stock"
                    : stock <= 5
                        ? `Only ${stock} left`
                        : "In stock";

            const q = $("#pdQty");

            q.max = Math.min(10, stock);
            q.value = stock ? 1 : 0;

            $$("[data-needs-stock]").forEach(x => {
                x.disabled = stock === 0;
            });

            return;

        }


        /* Product Image Selection */

        if (a === "pick-image") {

            $("#mainImg").src = b.dataset.src;

            $$(".thumbs button").forEach(x =>
                x.classList.remove("on")
            );

            b.classList.add("on");

            return;

        }


        /* Quantity Stepper */

        if (a === "qty-step") {

            const i = $(b.dataset.target);

            const n =
                Number(i.value) + Number(b.dataset.delta);

            i.value = Math.min(
                Number(i.max || 10),
                Math.max(1, n)
            );

            return;

        }


        /* Payment */

        if (a === "pay") {

            openPayment(b);
            return;

        }

    });


    /* ---------- Change Events ---------- */

    document.addEventListener("change", async e => {

        const i = e.target.closest("input[data-cart-qty]");

        if (i) {

            const j = await act(
                "/cart/update",
                {
                    variant_id: i.dataset.variant,
                    quantity: Number(i.value)
                },
                "Cart updated."
            );

            if (!j.ok) {
                setTimeout(() => location.reload(), 900);
            }

        }

        if (e.target.matches("[data-autosubmit]")) {
            e.target.form.submit();
        }

    });


    /* ---------- Profile Form ---------- */

    const pf = $("#profileForm");

    if (pf) {

        pf.addEventListener("submit", async e => {

            e.preventDefault();

            const d = Object.fromEntries(
                new FormData(pf)
            );

            if (d.full_name.trim().length < 1) {
                return toast("Enter your full name.", "error");
            }

            if (
                d.phone &&
                !/^[0-9]{10}$/.test(d.phone.trim())
            ) {
                return toast(
                    "Phone number must be exactly 10 digits.",
                    "error"
                );
            }

            await act(
                "/profile/update",
                d,
                "Profile updated.",
                {
                    btn: $("button[type=submit]", pf)
                }
            );

        });

    }


    /* ---------- Address Modal ---------- */

    function openAddressModal(addr) {

        const tpl = $("#addressTpl");

        if (!tpl) return;

        const ctl = openModal({

            title: addr
                ? "Edit address"
                : "Add a new address",

            html: tpl.innerHTML,
            wide: true,

            actions: [

                {
                    label: "Cancel",
                    cls: "outline"
                },

                {

                    label: "Save address",

                    onClick: async (c, btn) => {

                        const form = $("form", c.el);

                        const d = Object.fromEntries(
                            new FormData(form)
                        );

                        d.is_default = form.is_default.checked;

                        if (addr) {
                            d.id = addr.id;
                        }

                        const err = $(".err", c.el);

                        err.textContent = "";

                        if (!/^[0-9]{10}$/.test(d.phone)) {

                            return err.textContent =
                                "Phone number must be exactly 10 digits.";

                        }

                        if (!/^[0-9]{6}$/.test(d.postal_code)) {

                            return err.textContent =
                                "PIN code must be exactly 6 digits.";

                        }

                        btn.disabled = true;

                        const j = await api(
                            "/addresses/save",
                            d
                        );

                        btn.disabled = false;

                        if (!j.ok) {
                            return err.textContent = j.message;
                        }

                        c.close();
                        reloadWith(j.message);

                    }

                }

            ]

        });

        if (addr) {

            const f = $("form", ctl.el);

            Object.keys(addr).forEach(k => {

                if (f[k] && k !== "is_default") {
                    f[k].value = addr[k] ?? "";
                }

            });

            f.is_default.checked = !!addr.is_default;

        }

    }


    /* ---------- Fake Payment Gateway Popup ---------- */

    function openPayment(btn) {

        const addr = $('input[name="address"]:checked');

        if (!addr) {
            return toast(
                "Select a delivery address first.",
                "error"
            );
        }

        const amount = Number(btn.dataset.amount);

        let method = "card";


        /* Payment Method Panels */

        const panels = {

            card: `
                <div class="field">

                    <label>Card number</label>

                    <input
                        class="input"
                        id="pCard"
                        inputmode="numeric"
                        maxlength="19"
                        placeholder="4111 1111 1111 1111"
                    >

                </div>

                <div class="field">

                    <label>Name on card</label>

                    <input
                        class="input"
                        id="pName"
                        placeholder="As printed on card"
                    >

                </div>

                <div class="row2">

                    <div class="field">

                        <label>Expiry (MM/YY)</label>

                        <input
                            class="input"
                            id="pExp"
                            maxlength="5"
                            placeholder="08/29"
                        >

                    </div>

                    <div class="field">

                        <label>CVV</label>

                        <input
                            class="input"
                            id="pCvv"
                            type="password"
                            inputmode="numeric"
                            maxlength="3"
                            placeholder="•••"
                        >

                    </div>

                </div>
            `,

            upi: `
                <div class="field">

                    <label>UPI ID</label>

                    <input
                        class="input"
                        id="pUpi"
                        placeholder="name@bank"
                    >

                </div>
            `,

            netbanking: `
                <div class="field">

                    <label>Choose your bank</label>

                    <select class="input" id="pBank">

                        <option value="">Select bank</option>
                        <option>State Bank of India</option>
                        <option>HDFC Bank</option>
                        <option>ICICI Bank</option>
                        <option>Axis Bank</option>
                        <option>Punjab National Bank</option>

                    </select>

                </div>
            `,

            wallet: `
                <div class="field">

                    <label>Choose a wallet</label>

                    <select class="input" id="pWallet">

                        <option value="">Select wallet</option>
                        <option>Paytm Wallet</option>
                        <option>PhonePe Wallet</option>
                        <option>Amazon Pay</option>

                    </select>

                </div>
            `

        };


        const tabs = [
            ["card", "💳", "Card"],
            ["upi", "📲", "UPI"],
            ["netbanking", "🏦", "Net banking"],
            ["wallet", "👛", "Wallet"]
        ];


        const html = `

            <div class="demo-banner">

                Demo payment: no real money is charged.
                Do not enter real card details.

            </div>

            <div class="pm-tabs">

                ${tabs.map(t => `

                    <button
                        type="button"
                        class="pm-tab ${t[0] === "card" ? "on" : ""}"
                        data-m="${t[0]}"
                    >

                        <span>${t[1]}</span>
                        ${t[2]}

                    </button>

                `).join("")}

            </div>

            <div id="pPanel">
                ${panels.card}
            </div>

            <div class="err" id="pErr"></div>

            <div class="field">

                <label>Demo outcome</label>

                <select class="input" id="pSim">

                    <option value="success">
                        Payment succeeds
                    </option>

                    <option value="failure">
                        Payment fails (to test failure handling)
                    </option>

                </select>

            </div>

        `;


        const ctl = openModal({

            title: `Pay ${inr(amount)}`,

            html,

            actions: [

                {
                    label: "Cancel",
                    cls: "outline"
                },

                {
                    label: `Pay ${inr(amount)}`,
                    cls: "mango",
                    onClick: (c, b) => submit(c, b)
                }

            ]

        });


        const panel = $("#pPanel", ctl.el);


        /* Payment Tab Switching */

        $$(".pm-tab", ctl.el).forEach(t => {

            t.onclick = () => {

                method = t.dataset.m;

                $$(".pm-tab", ctl.el).forEach(x =>
                    x.classList.remove("on")
                );

                t.classList.add("on");

                panel.innerHTML = panels[method];

                bindCardFormat();

            };

        });


        /* Card Number and Expiry Formatting */

        function bindCardFormat() {

            const c = $("#pCard", ctl.el);
            const x = $("#pExp", ctl.el);

            if (c) {

                c.oninput = () => {

                    c.value = c.value
                        .replace(/\D/g, "")
                        .slice(0, 16)
                        .replace(/(.{4})/g, "$1 ")
                        .trim();

                };

            }

            if (x) {

                x.oninput = () => {

                    let v = x.value
                        .replace(/\D/g, "")
                        .slice(0, 4);

                    if (v.length > 2) {
                        v = v.slice(0, 2) + "/" + v.slice(2);
                    }

                    x.value = v;

                };

            }

        }

        bindCardFormat();


        /* Payment Validation */

        function validate() {

            if (method === "card") {

                if (
                    ($("#pCard").value.replace(/\s/g, "")).length !== 16
                ) {
                    return "Enter a 16-digit card number (demo: 4111 1111 1111 1111).";
                }

                if (!$("#pName").value.trim()) {
                    return "Enter the name on the card.";
                }

                const m = $("#pExp").value.match(/^(\d\d)\/(\d\d)$/);

                if (!m || +m[1] < 1 || +m[1] > 12) {
                    return "Enter a valid expiry date (MM/YY).";
                }

                if (!/^\d{3}$/.test($("#pCvv").value)) {
                    return "CVV must be 3 digits.";
                }

            }

            if (
                method === "upi" &&
                !/^[\w.\-]{2,}@[A-Za-z]{2,}$/.test($("#pUpi").value.trim())
            ) {
                return "Enter a valid UPI ID, like name@bank.";
            }

            if (
                method === "netbanking" &&
                !$("#pBank").value
            ) {
                return "Select your bank.";
            }

            if (
                method === "wallet" &&
                !$("#pWallet").value
            ) {
                return "Select a wallet.";
            }

            return "";

        }


        /* Submit Payment */

        async function submit(c, b) {

            const v = validate();

            if (v) {
                $("#pErr", c.el).textContent = v;
                return;
            }

            const sim = $("#pSim", c.el).value;

            c.body.innerHTML = `

                <div class="pay-state">

                    <div class="spinner"></div>

                    <h2>Processing payment…</h2>

                    <p class="muted">
                        Please don't close or refresh this window.
                    </p>

                </div>

            `;

            c.foot.innerHTML = "";


            const [j] = await Promise.all([

                api("/checkout/pay", {

                    address_id: addr.value,
                    method,
                    simulate: sim,
                    idempotency_key: btn.dataset.key

                }),

                new Promise(r => setTimeout(r, 1800))

            ]);


            if (!j.ok) {

                c.body.innerHTML = `

                    <div class="pay-state">

                        <div class="tick bad">!</div>

                        <h2>We couldn't place your order</h2>

                        <p class="muted">
                            ${esc(j.message)}
                        </p>

                    </div>

                `;

                const close = document.createElement("button");

                close.className = "btn";
                close.textContent = "Back to checkout";

                close.onclick = () => {

                    c.close();

                    if (/expired|refresh|stock|cart/i.test(j.message)) {
                        location.reload();
                    }

                };

                c.foot.appendChild(close);

                return;

            }


            if (j.status === "success") {

                c.body.innerHTML = `

                    <div class="pay-state">

                        <div class="tick ok">✓</div>

                        <h2>Payment successful</h2>

                        <p class="muted">

                            Order <b>${esc(j.order_number)}</b>
                            is confirmed.

                            Taking you to your order…

                        </p>

                    </div>

                `;

                setTimeout(() => {
                    location.href = j.redirect;
                }, 1600);

            } else {

                c.body.innerHTML = `

                    <div class="pay-state">

                        <div class="tick bad">✕</div>

                        <h2>Payment failed</h2>

                        <p class="muted">

                            Nothing was charged.
                            Your cart is still saved,
                            so you can try again.

                        </p>

                    </div>

                `;

                const retry = document.createElement("button");

                retry.className = "btn";
                retry.textContent = "Try again";

                retry.onclick = () => {
                    location.href = B + "/checkout";
                };

                c.foot.appendChild(retry);

            }

        }

    }


    /* ---------- Boot / Initialization ---------- */

    document.addEventListener("DOMContentLoaded", () => {

        /* Restore Toast */

        const saved = sessionStorage.getItem("mh_toast");

        if (saved) {

            sessionStorage.removeItem("mh_toast");

            const t = JSON.parse(saved);

            toast(t.msg, t.type);

        }


        /* Flash Messages */

        const fl = $("#flashData");

        if (fl) {

            JSON.parse(fl.dataset.messages || "[]").forEach(m => {

                toast(
                    m[1],
                    m[0] === "error" ? "error" : "info"
                );

            });

        }


        /* Cart Count */

        $$("[data-cart-count]").forEach(e => {
            e.dataset.n = e.textContent.trim();
        });


        /* Checkout Address Prompt */

        if ($("#noAddressPrompt")) {

            setTimeout(() => {
                openAddressModal(null);
            }, 400);

        }

    });


    /* ---------- Public API ---------- */

    window.MH = {
        toast,
        openModal,
        confirmBox,
        api
    };

})();
