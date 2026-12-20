(function () {
  "use strict";

  var currentScript = document.currentScript;
  var baseUrl = window.location.origin;
  if (currentScript && currentScript.src) {
    try {
      baseUrl = new URL(currentScript.src).origin;
    } catch (_) {
      baseUrl = window.location.origin;
    }
  }

  if (!document.querySelector('link[href*="Space+Grotesk"]')) {
    var fontLink = document.createElement("link");
    fontLink.rel = "stylesheet";
    fontLink.href =
      "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@700&display=swap";
    document.head.appendChild(fontLink);
  }

  var SESSION_ID_KEY = "technest_chat_session_id";
  var HISTORY_KEY = "technest_chat_history";
  var CART_KEY = "technest_cart";
  var ORDERS_KEY = "technest_orders";
  var NUDGE_SEEN_KEY = "technest_nudge_seen";
  var FORCE_MOCK = new URLSearchParams(window.location.search).get("mock") === "1";

  function safeSessionGet(key) {
    try {
      return window.sessionStorage.getItem(key);
    } catch (_) {
      return null;
    }
  }

  function safeSessionSet(key, val) {
    try {
      window.sessionStorage.setItem(key, val);
    } catch (_) {}
  }

  function safeSessionRemove(key) {
    try {
      window.sessionStorage.removeItem(key);
    } catch (_) {}
  }

  function safeLocalGet(key) {
    try {
      return window.localStorage.getItem(key);
    } catch (_) {
      return null;
    }
  }

  var sessionId = safeSessionGet(SESSION_ID_KEY);
  if (!sessionId) {
    sessionId = "sess_" + Math.random().toString(36).slice(2, 10);
    safeSessionSet(SESSION_ID_KEY, sessionId);
  }

  var INTENT_LABELS = {
    greeting: "Greeting",
    goodbye: "Goodbye",
    thanks: "Thanks",
    products: "Products",
    pricing: "Pricing",
    order_status: "Order Status",
    shipping: "Shipping",
    returns: "Returns",
    refunds: "Refunds",
    payment_methods: "Payment Methods",
    warranty: "Warranty",
    discounts: "Discounts",
    store_hours: "Store Hours",
    contact: "Contact",
    talk_to_human: "Support Team"
  };

  var CONTACT_CONFIG = {
    hours: "[HOURS]",
    email: "[SUPPORT EMAIL]",
    phone: "[PHONE]"
  };

  var FALLBACK_REPLY =
    "I couldn't find that in our policies and I don't want to guess. Our team can answer it.";
  var GREETING_TEXT =
    "Hi! I'm the TechNest assistant. Ask me about orders, shipping, returns or products.";
  var GREETING_QR = ["Track my order", "Shipping times", "Returns"];

  var SVG_NS = "http://www.w3.org/2000/svg";

  function makeSvg(size, paths) {
    var svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("width", String(size));
    svg.setAttribute("height", String(size));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.8");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    paths.forEach(function (item) {
      var el = document.createElementNS(SVG_NS, item.tag);
      Object.keys(item.attrs).forEach(function (k) {
        el.setAttribute(k, item.attrs[k]);
      });
      svg.appendChild(el);
    });
    return svg;
  }

  function chatBubbleIcon() {
    return makeSvg(26, [
      {
        tag: "path",
        attrs: {
          d: "M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"
        }
      }
    ]);
  }

  function botIcon(size) {
    return makeSvg(size, [
      { tag: "rect", attrs: { x: "4", y: "8", width: "16", height: "11", rx: "3" } },
      { tag: "path", attrs: { d: "M12 4v4" } },
      { tag: "circle", attrs: { cx: "12", cy: "3", r: "1" } },
      { tag: "path", attrs: { d: "M9 13h.01" } },
      { tag: "path", attrs: { d: "M15 13h.01" } }
    ]);
  }

  function closeIcon() {
    return makeSvg(20, [
      { tag: "path", attrs: { d: "M18 6 6 18" } },
      { tag: "path", attrs: { d: "m6 6 12 12" } }
    ]);
  }

  function sendArrowIcon() {
    return makeSvg(20, [
      { tag: "path", attrs: { d: "M5 12h14" } },
      { tag: "path", attrs: { d: "m13 6 6 6-6 6" } }
    ]);
  }

  function thumbUpIcon() {
    return makeSvg(15, [
      {
        tag: "path",
        attrs: {
          d: "M7 10v10M3 10h4v10H3a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1zm4 0 3.2-6.4A1.5 1.5 0 0 1 11.6 3h.4a2 2 0 0 1 2 2v4h4.2a2 2 0 0 1 2 2.3l-1 6A2 2 0 0 1 17.2 19H7"
        }
      }
    ]);
  }

  function thumbDownIcon() {
    return makeSvg(15, [
      {
        tag: "path",
        attrs: {
          d: "M7 14V4M3 14h4V4H3a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1zm4 0 3.2 6.4A1.5 1.5 0 0 0 11.6 21h.4a2 2 0 0 0 2-2v-4h4.2a2 2 0 0 0 2-2.3l-1-6A2 2 0 0 0 17.2 5H7"
        }
      }
    ]);
  }

  function lookupSavedOrder(orderId) {
    var clean = String(orderId || "").trim().toUpperCase();
    if (!clean) {
      return null;
    }
    var raw = safeLocalGet(ORDERS_KEY);
    if (!raw) {
      return null;
    }
    try {
      var orders = JSON.parse(raw);
      if (!Array.isArray(orders)) {
        return null;
      }
      for (var i = 0; i < orders.length; i++) {
        if (String(orders[i].orderId || "").toUpperCase() === clean) {
          return orders[i];
        }
      }
    } catch (_) {}
    return null;
  }

  function readCartItems() {
    if (window.TechNestStore && typeof window.TechNestStore.getCart === "function") {
      try {
        var live = window.TechNestStore.getCart();
        if (Array.isArray(live)) {
          return live;
        }
      } catch (_) {}
    }
    var raw = safeLocalGet(CART_KEY);
    if (!raw) {
      return [];
    }
    try {
      var parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (_) {
      return [];
    }
  }

  function isCartDetailsQuery(text) {
    var q = String(text || "").trim().toLowerCase();
    if (!q) return false;
    // Do not hijack "add <product> to cart" requests
    if (/\badd\b/.test(q) && /\bcart\b/.test(q) && !/\bwhat/.test(q)) {
      return false;
    }
    return (
      /^cart$/.test(q) ||
      /\b(my cart|the cart|in cart|cart details|cart status|cart total|cart items|cart summary|view cart|show cart|check cart|open cart|empty cart)\b/.test(q) ||
      /\b(what('?s| is) in (my )?cart|how many items (are )?in (my )?cart)\b/.test(q)
    );
  }

  function handleCartDetailsQuery() {
    var items = readCartItems();
    if (!items.length) {
      appendBotMessage({
        text: "Your cart is currently empty. Ask me to show laptops, audio, or wearables to add an item.",
        source: "retrieval",
        intent: "products",
        quickReplies: ["Show me laptops", "Shipping times", "Returns"]
      });
      return;
    }

    var totalQty = 0;
    var totalDemo = 0;
    var lines = [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var qty = Number(it.qty) || 1;
      var unit = Number(it.demoPrice) || 0;
      var lineTotal = unit * qty;
      totalQty += qty;
      totalDemo += lineTotal;
      lines.push(
        "• " +
          it.name +
          " × " +
          qty +
          " — ₹" +
          lineTotal.toLocaleString("en-IN") +
          " (Demo price: ₹" +
          unit.toLocaleString("en-IN") +
          " each)"
      );
    }

    var reply =
      "Your cart has " +
      totalQty +
      " item(s) (Demo Order Total: ₹" +
      totalDemo.toLocaleString("en-IN") +
      "):\n" +
      lines.join("\n") +
      "\n\nDemo store, no real payment.";

    appendBotMessage({
      text: reply,
      source: "retrieval",
      intent: "products",
      quickReplies: ["Open cart", "Shipping times", "Returns"]
    });
  }

  function findExactProductInMessage(query) {
    var catalog =
      window.TechNestStore && typeof window.TechNestStore.getProducts === "function"
        ? window.TechNestStore.getProducts()
        : [];
    var q = String(query || "").toLowerCase();
    for (var i = 0; i < catalog.length; i++) {
      var p = catalog[i];
      if (q.indexOf(p.name.toLowerCase()) !== -1) {
        return p;
      }
    }
    return null;
  }

  function findStoreProduct(query) {
    var catalog =
      window.TechNestStore && typeof window.TechNestStore.getProducts === "function"
        ? window.TechNestStore.getProducts()
        : [];
    if (!catalog.length) {
      return {
        id: "ultrabook-14",
        name: "Ultrabook 14",
        priceLabel: "From ₹[PRICE]"
      };
    }
    var q = String(query || "").toLowerCase();
    for (var i = 0; i < catalog.length; i++) {
      var p = catalog[i];
      if (
        q.indexOf(p.name.toLowerCase()) !== -1 ||
        q.indexOf(p.category.toLowerCase()) !== -1
      ) {
        return p;
      }
    }
    if (q.indexOf("headphone") !== -1 || q.indexOf("audio") !== -1 || q.indexOf("earbud") !== -1) {
      return catalog.find(function (p) { return p.category === "audio"; }) || catalog[0];
    }
    if (q.indexOf("watch") !== -1 || q.indexOf("wearable") !== -1 || q.indexOf("band") !== -1) {
      return catalog.find(function (p) { return p.category === "wearables"; }) || catalog[0];
    }
    return catalog[0];
  }

  function mockChatReply(message) {
    var q = message.toLowerCase();
    return new Promise(function (resolve) {
      setTimeout(function () {
        if (q.indexOf("return") !== -1) {
          resolve({
            message_id: "mock_" + Date.now(),
            reply:
              "You can return unused items in original packaging within 30 days of delivery.",
            intent: "returns",
            confidence: 0.94,
            source: "retrieval",
            quick_replies: ["Shipping times", "Talk to human"]
          });
        } else if (q.indexOf("ship") !== -1) {
          resolve({
            message_id: "mock_" + Date.now(),
            reply:
              "Standard shipping takes 3-5 business days (free over $50). Express takes 1-2 business days.",
            intent: "shipping",
            confidence: 0.92,
            source: "retrieval",
            quick_replies: ["Track my order", "Returns"]
          });
        } else if (q.indexOf("order") !== -1 || q.indexOf("track") !== -1) {
          resolve({
            message_id: "mock_" + Date.now(),
            reply: "Please enter your demo order number (for example, TN-123456) to check its status.",
            intent: "order_status",
            confidence: 0.9,
            source: "retrieval",
            quick_replies: ["Shipping times", "Talk to human"]
          });
        } else if (
          q.indexOf("product") !== -1 ||
          q.indexOf("laptop") !== -1 ||
          q.indexOf("ultrabook") !== -1 ||
          q.indexOf("watch") !== -1 ||
          q.indexOf("headphone") !== -1 ||
          q.indexOf("buy") !== -1 ||
          q.indexOf("see ") !== -1
        ) {
          resolve({
            message_id: "mock_" + Date.now(),
            reply: "Here is a featured TechNest item matching your request:",
            intent: "products",
            confidence: 0.91,
            source: "retrieval",
            quick_replies: ["Shipping times", "Returns"]
          });
        } else if (q.indexOf("human") !== -1 || q.indexOf("agent") !== -1) {
          resolve({
            message_id: "mock_" + Date.now(),
            reply: "talk_to_human",
            intent: "talk_to_human",
            confidence: 0.96,
            source: "retrieval",
            quick_replies: ["Help topics"]
          });
        } else {
          resolve({
            message_id: "mock_" + Date.now(),
            reply: FALLBACK_REPLY,
            intent: null,
            confidence: 0.25,
            source: "fallback",
            quick_replies: ["Talk to human", "Help topics"]
          });
        }
      }, 600);
    });
  }

  // Mount Shadow DOM
  var host = document.createElement("div");
  host.id = "technest-chat-widget";
  document.body.appendChild(host);

  var shadow = host.attachShadow({ mode: "open" });

  var styleLink = document.createElement("link");
  styleLink.rel = "stylesheet";
  styleLink.href = baseUrl + "/static/widget.css";
  shadow.appendChild(styleLink);

  var nudge = document.createElement("div");
  nudge.className = "tn-nudge";
  nudge.textContent = "Need help with an order or a product? Ask me.";

  var launcher = document.createElement("button");
  launcher.className = "tn-launcher";
  launcher.type = "button";
  launcher.setAttribute("aria-label", "Open chat");
  launcher.appendChild(chatBubbleIcon());

  var win = document.createElement("section");
  win.className = "tn-window";
  win.setAttribute("role", "dialog");
  win.setAttribute("aria-label", "TechNest Assistant");

  var header = document.createElement("header");
  header.className = "tn-header";

  var headerLeft = document.createElement("div");
  headerLeft.className = "tn-header-left";

  var headerAvatar = document.createElement("div");
  headerAvatar.className = "tn-header-avatar";
  headerAvatar.appendChild(botIcon(20));

  var titleWrap = document.createElement("div");
  titleWrap.className = "tn-title-wrap";

  var title = document.createElement("div");
  title.className = "tn-title";
  title.textContent = "TechNest Assistant";

  var status = document.createElement("div");
  status.className = "tn-status";
  var onlineDot = document.createElement("span");
  onlineDot.className = "tn-online-dot";
  onlineDot.setAttribute("aria-hidden", "true");
  var statusText = document.createElement("span");
  statusText.textContent = "Online · replies instantly";
  status.appendChild(onlineDot);
  status.appendChild(statusText);

  titleWrap.appendChild(title);
  titleWrap.appendChild(status);
  headerLeft.appendChild(headerAvatar);
  headerLeft.appendChild(titleWrap);

  var headerActions = document.createElement("div");
  headerActions.className = "tn-header-actions";

  var newChatBtn = document.createElement("button");
  newChatBtn.className = "tn-new-chat";
  newChatBtn.type = "button";
  newChatBtn.textContent = "New chat";
  newChatBtn.setAttribute("aria-label", "New chat");

  var closeBtn = document.createElement("button");
  closeBtn.className = "tn-close";
  closeBtn.type = "button";
  closeBtn.setAttribute("aria-label", "Close chat");
  closeBtn.appendChild(closeIcon());

  headerActions.appendChild(newChatBtn);
  headerActions.appendChild(closeBtn);
  header.appendChild(headerLeft);
  header.appendChild(headerActions);

  var messagesEl = document.createElement("div");
  messagesEl.className = "tn-messages";
  messagesEl.setAttribute("role", "log");
  messagesEl.setAttribute("aria-live", "polite");

  var composerWrap = document.createElement("div");
  composerWrap.className = "tn-composer-wrap";

  var charCountEl = document.createElement("div");
  charCountEl.className = "tn-char-count";

  var composer = document.createElement("form");
  composer.className = "tn-composer";

  var inputId = "tn-chat-input";
  var label = document.createElement("label");
  label.className = "tn-sr-only";
  label.setAttribute("for", inputId);
  label.textContent = "Type your question";

  var input = document.createElement("input");
  input.id = inputId;
  input.className = "tn-input";
  input.type = "text";
  input.maxLength = 500;
  input.placeholder = "Type your question…";

  var sendBtn = document.createElement("button");
  sendBtn.className = "tn-send";
  sendBtn.type = "submit";
  sendBtn.setAttribute("aria-label", "Send message");
  sendBtn.disabled = true;
  sendBtn.appendChild(sendArrowIcon());

  composer.appendChild(label);
  composer.appendChild(input);
  composer.appendChild(sendBtn);

  composerWrap.appendChild(charCountEl);
  composerWrap.appendChild(composer);

  win.appendChild(header);
  win.appendChild(messagesEl);
  win.appendChild(composerWrap);

  shadow.appendChild(nudge);
  shadow.appendChild(launcher);
  shadow.appendChild(win);

  var hasOpened = safeSessionGet(NUDGE_SEEN_KEY) === "1";
  var isPending = false;
  var awaitingOrderId = false;
  var lastFailedMessage = "";
  var activeQuickRepliesEl = null;
  var typingGroupEl = null;
  var history = [];

  var nudgeTimer = setTimeout(function () {
    if (!hasOpened) {
      nudge.classList.add("visible");
    }
  }, 5000);

  function saveHistory() {
    safeSessionSet(HISTORY_KEY, JSON.stringify(history));
  }

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function updateComposerState() {
    var len = input.value.length;
    if (len >= 400) {
      charCountEl.textContent = len + " / 500";
      charCountEl.classList.add("visible");
    } else {
      charCountEl.textContent = "";
      charCountEl.classList.remove("visible");
    }
    sendBtn.disabled = isPending || !input.value.trim();
  }

  function clearActiveQuickReplies() {
    if (activeQuickRepliesEl && activeQuickRepliesEl.parentNode) {
      activeQuickRepliesEl.parentNode.removeChild(activeQuickRepliesEl);
    }
    activeQuickRepliesEl = null;
  }

  function showTyping() {
    if (typingGroupEl) {
      return;
    }
    var group = document.createElement("div");
    group.className = "tn-msg-group";

    var row = document.createElement("div");
    row.className = "tn-msg-row bot";

    var avatar = document.createElement("div");
    avatar.className = "tn-bot-avatar";
    avatar.appendChild(botIcon(15));

    var col = document.createElement("div");
    col.className = "tn-bot-col";

    var bubble = document.createElement("div");
    bubble.className = "tn-bubble";
    bubble.setAttribute("aria-label", "Assistant is typing");

    var dots = document.createElement("div");
    dots.className = "tn-typing-dots";
    for (var i = 0; i < 3; i++) {
      var dot = document.createElement("span");
      dot.className = "tn-dot";
      dots.appendChild(dot);
    }

    bubble.appendChild(dots);
    col.appendChild(bubble);
    row.appendChild(avatar);
    row.appendChild(col);
    group.appendChild(row);
    messagesEl.appendChild(group);
    typingGroupEl = group;
    scrollToBottom();
  }

  function hideTyping() {
    if (typingGroupEl && typingGroupEl.parentNode) {
      typingGroupEl.parentNode.removeChild(typingGroupEl);
    }
    typingGroupEl = null;
  }

  function renderTalkToHumanBubble(bubble) {
    bubble.appendChild(
      document.createTextNode("Our team is available " + CONTACT_CONFIG.hours + ". Email ")
    );
    var mail = document.createElement("a");
    mail.href = "mailto:" + CONTACT_CONFIG.email;
    mail.textContent = CONTACT_CONFIG.email;
    bubble.appendChild(mail);
    bubble.appendChild(document.createTextNode(" or call "));
    var tel = document.createElement("a");
    tel.href = "tel:" + CONTACT_CONFIG.phone;
    tel.textContent = CONTACT_CONFIG.phone;
    bubble.appendChild(tel);
    bubble.appendChild(document.createTextNode(" and mention this chat."));
  }

  function appendUserMessage(text, skipSave) {
    var group = document.createElement("div");
    group.className = "tn-msg-group";

    var row = document.createElement("div");
    row.className = "tn-msg-row user";

    var bubble = document.createElement("div");
    bubble.className = "tn-bubble";
    bubble.textContent = text;

    row.appendChild(bubble);
    group.appendChild(row);
    messagesEl.appendChild(group);

    if (!skipSave) {
      history.push({ role: "user", text: text });
      saveHistory();
    }
    scrollToBottom();
  }

  function sendFeedback(messageId, rating) {
    if (FORCE_MOCK || String(messageId).indexOf("mock_") === 0) {
      return Promise.resolve();
    }
    return fetch(baseUrl + "/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message_id: messageId, rating: rating })
    }).catch(function () {});
  }

  function appendBotMessage(options, skipSave) {
    var group = document.createElement("div");
    group.className = "tn-msg-group";

    var row = document.createElement("div");
    row.className = "tn-msg-row bot";

    var avatar = document.createElement("div");
    avatar.className = "tn-bot-avatar";
    avatar.appendChild(botIcon(15));

    var col = document.createElement("div");
    col.className = "tn-bot-col";

    var bubble = document.createElement("div");
    bubble.className = "tn-bubble";
    if (options.isHumanContact) {
      renderTalkToHumanBubble(bubble);
    } else {
      bubble.textContent = options.text;
    }
    col.appendChild(bubble);

    if (options.productCard) {
      var card = document.createElement("div");
      card.className = "tn-product-card";

      var info = document.createElement("div");
      info.className = "tn-product-info";
      var pName = document.createElement("span");
      pName.className = "tn-product-name";
      pName.textContent = options.productCard.name;
      var pPrice = document.createElement("span");
      pPrice.className = "tn-product-price";
      pPrice.textContent = options.productCard.priceLabel;
      info.appendChild(pName);
      info.appendChild(pPrice);

      var addBtn = document.createElement("button");
      addBtn.type = "button";
      addBtn.className = "tn-card-add";
      addBtn.textContent = "Add to cart";
      addBtn.addEventListener("click", function () {
        if (window.TechNestStore && typeof window.TechNestStore.addToCart === "function") {
          window.TechNestStore.addToCart(options.productCard.id);
        }
        addBtn.textContent = "Added";
      });

      card.appendChild(info);
      card.appendChild(addBtn);
      col.appendChild(card);
    }

    if (options.source === "retrieval" || options.source === "generative") {
      var meta = document.createElement("div");
      meta.className = "tn-meta-row";

      var sectionName =
        options.source === "generative"
          ? "Store Guide (AI)"
          : INTENT_LABELS[options.intent] || "Store FAQ";

      var pill = document.createElement("span");
      pill.className = "tn-source-pill";
      pill.textContent = "Source: " + sectionName;
      meta.appendChild(pill);

      if (options.messageId) {
        if (options.feedbackSaved) {
          var savedInit = document.createElement("span");
          savedInit.className = "tn-fb-saved";
          savedInit.textContent = "Thanks, your feedback was saved.";
          meta.appendChild(savedInit);
        } else {
          var fbGroup = document.createElement("div");
          fbGroup.className = "tn-fb-group";

          var upBtn = document.createElement("button");
          upBtn.type = "button";
          upBtn.className = "tn-fb-btn";
          upBtn.setAttribute("aria-label", "Helpful");
          upBtn.appendChild(thumbUpIcon());

          var downBtn = document.createElement("button");
          downBtn.type = "button";
          downBtn.className = "tn-fb-btn";
          downBtn.setAttribute("aria-label", "Not helpful");
          downBtn.appendChild(thumbDownIcon());

          function handleFeedback(rating) {
            sendFeedback(options.messageId, rating);
            var saved = document.createElement("span");
            saved.className = "tn-fb-saved";
            saved.textContent = "Thanks, your feedback was saved.";
            if (fbGroup.parentNode) {
              fbGroup.parentNode.replaceChild(saved, fbGroup);
            }
            for (var h = history.length - 1; h >= 0; h--) {
              if (history[h].messageId === options.messageId) {
                history[h].feedbackSaved = true;
                saveHistory();
                break;
              }
            }
          }

          upBtn.addEventListener("click", function () {
            handleFeedback("up");
          });
          downBtn.addEventListener("click", function () {
            handleFeedback("down");
          });

          fbGroup.appendChild(upBtn);
          fbGroup.appendChild(downBtn);
          meta.appendChild(fbGroup);
        }
      }

      col.appendChild(meta);
    }

    row.appendChild(avatar);
    row.appendChild(col);
    group.appendChild(row);

    if (options.quickReplies && options.quickReplies.length) {
      var qrWrap = document.createElement("div");
      qrWrap.className = "tn-quick-replies";

      options.quickReplies.forEach(function (item) {
        var labelText = typeof item === "string" ? item : item.label;
        var isPrimary = typeof item === "object" && item.primary;
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "tn-qr-btn" + (isPrimary ? " primary" : "");
        btn.textContent = labelText;
        btn.addEventListener("click", function () {
          if (labelText === "Retry" && lastFailedMessage) {
            sendMessage(lastFailedMessage);
          } else if (labelText === "Open cart") {
            clearActiveQuickReplies();
            if (window.TechNestStore && typeof window.TechNestStore.openCart === "function") {
              closeChat();
              window.TechNestStore.openCart();
            } else {
              sendMessage("what is in my cart");
            }
          } else if (labelText === "Help topics") {
            clearActiveQuickReplies();
            appendUserMessage("Help topics");
            appendBotMessage({
              text: "Here are the topics I can help with right away:",
              source: null,
              quickReplies: ["Track my order", "Shipping times", "Returns", "Talk to human"]
            });
          } else {
            sendMessage(labelText);
          }
        });
        qrWrap.appendChild(btn);
      });

      group.appendChild(qrWrap);
      activeQuickRepliesEl = qrWrap;
    }

    messagesEl.appendChild(group);

    if (!skipSave) {
      history.push({
        role: "bot",
        text: options.text || "",
        isHumanContact: !!options.isHumanContact,
        source: options.source || null,
        intent: options.intent || null,
        messageId: options.messageId || null,
        productCard: options.productCard || null,
        quickReplies: options.quickReplies || [],
        feedbackSaved: !!options.feedbackSaved
      });
      saveHistory();
    }
    scrollToBottom();
  }

  function requestChat(text) {
    if (FORCE_MOCK) {
      return mockChatReply(text);
    }

    var controller = new AbortController();
    var timer = setTimeout(function () {
      controller.abort();
    }, 8000);

    return fetch(baseUrl + "/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: sessionId }),
      signal: controller.signal
    })
      .then(function (res) {
        clearTimeout(timer);
        if (!res.ok) {
          var err = new Error("HTTP " + res.status);
          err.isHttp = true;
          throw err;
        }
        return res.json();
      })
      .catch(function (err) {
        clearTimeout(timer);
        if (err && (err.isHttp || err.name === "AbortError")) {
          throw err;
        }
        return mockChatReply(text);
      });
  }

  function handleOrderTrackingInput(text) {
    awaitingOrderId = false;
    var found = lookupSavedOrder(text);
    if (found) {
      appendBotMessage({
        text:
          "Order " +
          found.orderId +
          " (" +
          found.itemCount +
          " item(s)): " +
          (found.status || "Order confirmed — preparing for dispatch") +
          ". (Demo store, no real payment.)",
        source: "retrieval",
        intent: "order_status",
        quickReplies: ["Shipping times", "Returns", "Talk to human"]
      });
    } else {
      appendBotMessage({
        text:
          "Order not found for \"" +
          text +
          "\". Only demo orders placed in this browser can be tracked here.",
        source: "retrieval",
        intent: "order_status",
        quickReplies: ["Track my order", "Talk to human"]
      });
    }
  }

  function sendMessage(rawText) {
    var text = (rawText || "").trim();
    if (!text || isPending) {
      return;
    }

    clearActiveQuickReplies();
    appendUserMessage(text);
    input.value = "";
    updateComposerState();

    // Direct cart lookup from browser localStorage / store state
    if (isCartDetailsQuery(text)) {
      isPending = true;
      updateComposerState();
      showTyping();
      setTimeout(function () {
        hideTyping();
        handleCartDetailsQuery();
        isPending = false;
        updateComposerState();
        input.focus();
      }, 250);
      return;
    }

    // Direct order-number lookup when the bot asked for an order ID
    var looksLikeOrderCode = /^TN-[A-Z0-9]{4,}$/i.test(text);
    if (awaitingOrderId || looksLikeOrderCode) {
      isPending = true;
      updateComposerState();
      showTyping();
      setTimeout(function () {
        hideTyping();
        handleOrderTrackingInput(text);
        isPending = false;
        updateComposerState();
        input.focus();
      }, 300);
      return;
    }

    isPending = true;
    updateComposerState();
    showTyping();

    requestChat(text)
      .then(function (data) {
        hideTyping();
        lastFailedMessage = "";

        if (data.source === "fallback") {
          var exactProd = findExactProductInMessage(text);
          if (exactProd) {
            var specsText =
              Array.isArray(exactProd.specs) && exactProd.specs.length
                ? " Specs: " + exactProd.specs.join("; ") + "."
                : "";
            appendBotMessage({
              text: exactProd.name + ": " + exactProd.shortDescription + specsText,
              source: "retrieval",
              intent: "products",
              messageId: data.message_id,
              productCard: {
                id: exactProd.id,
                name: exactProd.name,
                priceLabel: exactProd.priceLabel
              },
              quickReplies: ["Open cart", "Shipping times", "Warranty"]
            });
            return;
          }
          appendBotMessage({
            text: FALLBACK_REPLY,
            source: "fallback",
            messageId: data.message_id,
            quickReplies: [
              { label: "Talk to human", primary: true },
              { label: "Help topics", primary: false }
            ]
          });
          return;
        }

        if (data.intent === "talk_to_human") {
          appendBotMessage({
            text: "",
            isHumanContact: true,
            source: data.source,
            intent: data.intent,
            messageId: data.message_id,
            quickReplies: data.quick_replies || ["Help topics"]
          });
          return;
        }

        if (data.intent === "order_status") {
          awaitingOrderId = true;
          appendBotMessage({
            text:
              "Please enter your demo order number (for example, TN-123456) and I will check its status.",
            source: data.source,
            intent: data.intent,
            messageId: data.message_id,
            quickReplies: ["Shipping times", "Talk to human"]
          });
          return;
        }

        var productCard = null;
        if (data.intent === "products") {
          var matched = findStoreProduct(text);
          productCard = {
            id: matched.id,
            name: matched.name,
            priceLabel: matched.priceLabel
          };
        }

        appendBotMessage({
          text: data.reply,
          source: data.source,
          intent: data.intent,
          messageId: data.message_id,
          productCard: productCard,
          quickReplies: data.quick_replies || []
        });
      })
      .catch(function () {
        hideTyping();
        lastFailedMessage = text;
        appendBotMessage({
          text: "Something went wrong. Please try again.",
          source: null,
          quickReplies: ["Retry", "Talk to human"]
        });
      })
      .finally(function () {
        isPending = false;
        updateComposerState();
        input.focus();
      });
  }

  function resetChat() {
    history = [];
    awaitingOrderId = false;
    lastFailedMessage = "";
    safeSessionRemove(HISTORY_KEY);
    messagesEl.textContent = "";
    activeQuickRepliesEl = null;
    appendBotMessage({
      text: GREETING_TEXT,
      source: null,
      quickReplies: GREETING_QR
    });
    input.focus();
  }

  function restoreOrInitChat() {
    var raw = safeSessionGet(HISTORY_KEY);
    if (raw) {
      try {
        var parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length) {
          history = parsed;
          for (var i = 0; i < history.length; i++) {
            var item = history[i];
            if (item.role === "user") {
              appendUserMessage(item.text, true);
            } else {
              var isLast = i === history.length - 1;
              appendBotMessage(
                {
                  text: item.text,
                  isHumanContact: item.isHumanContact,
                  source: item.source,
                  intent: item.intent,
                  messageId: item.messageId,
                  productCard: item.productCard,
                  quickReplies: isLast ? item.quickReplies : [],
                  feedbackSaved: item.feedbackSaved
                },
                true
              );
            }
          }
          return;
        }
      } catch (_) {}
    }

    appendBotMessage({
      text: GREETING_TEXT,
      source: null,
      quickReplies: GREETING_QR
    });
  }

  function openChat(prefillQuestion) {
    hasOpened = true;
    safeSessionSet(NUDGE_SEEN_KEY, "1");
    clearTimeout(nudgeTimer);
    nudge.classList.remove("visible");
    win.classList.add("open");
    launcher.style.display = "none";
    if (typeof prefillQuestion === "string" && prefillQuestion.trim()) {
      input.value = prefillQuestion.trim();
      updateComposerState();
    }
    input.focus();
  }

  function closeChat() {
    win.classList.remove("open");
    launcher.style.display = "flex";
    launcher.focus();
  }

  launcher.addEventListener("click", function () {
    openChat();
  });
  closeBtn.addEventListener("click", closeChat);
  newChatBtn.addEventListener("click", resetChat);

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && win.classList.contains("open")) {
      closeChat();
    }
  });

  input.addEventListener("input", updateComposerState);

  composer.addEventListener("submit", function (event) {
    event.preventDefault();
    sendMessage(input.value);
  });

  // Expose minimal bridge so storefront buttons ("Ask the assistant about this") can open & prefill
  window.TechNestChat = {
    open: openChat,
    close: closeChat
  };

  restoreOrInitChat();
})();
