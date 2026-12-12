import { installDrawCaptions } from './chat-draw-turns.js';
import { installReplyDisplay } from './chat-replies.js';

(() => {
  "use strict";

  function install() {
    if (window.self !== window.top || document.getElementById("wanfeng-tarot-style")) return;

    installReplyDisplay();
    installDrawCaptions();

    const style = document.createElement("style");
    style.id = "wanfeng-tarot-style";
    style.textContent = `
      #wanfeng-tarot-button {
        display: inline-flex; align-items: center; justify-content: center; gap: .4rem;
        flex: none; margin-inline: .12rem; padding: .25rem .55rem;
        min-height: 1.95rem; border: 1px solid transparent; border-radius: 1rem;
        background: #f5f1e8; color: #625038; font: inherit; font-size: .81rem;
        white-space: nowrap; cursor: pointer; transition: background-color .15s, transform .15s;
      }
      #wanfeng-tarot-button:hover { background: #ebe2d1; }
      #wanfeng-tarot-button:active { transform: scale(.95); }
      #wanfeng-tarot-button:focus-visible { outline: 2px solid #937545; outline-offset: 1px; }
      .dark #wanfeng-tarot-button { background: #342e27; color: #e5d3b1; }
      .dark #wanfeng-tarot-button:hover { background: #453b2e; }
      #wanfeng-tarot-button span {
        display: grid; place-items: center; width: .72rem; height: .98rem;
        border: 1px solid currentColor; border-radius: 2px; transform: rotate(-10deg);
        box-shadow: 2px 1px 0 -1px currentColor; font-size: .6rem; line-height: 1;
      }
      [data-wanfeng-table="side"] { padding-right: var(--wanfeng-table-width); }
      [data-wanfeng-table="top"] { padding-top: var(--wanfeng-table-height); }
      #wanfeng-tarot-dialog {
        position: absolute; top: 0; right: 0; z-index: 35; overflow: hidden;
        margin: 0; padding: 0; border: 0; background: #f7f4ed;
      }
      #wanfeng-tarot-dialog[hidden] { display: none; }
      [data-wanfeng-table="side"] > #wanfeng-tarot-dialog {
        width: var(--wanfeng-table-width); height: 100%; border-left: 1px solid #d2c9b8;
      }
      [data-wanfeng-table="top"] > #wanfeng-tarot-dialog {
        width: 100%; height: var(--wanfeng-table-height); border-bottom: 1px solid #d2c9b8;
      }
      #wanfeng-tarot-dialog iframe { display: block; width: 100%; height: 100%; border: 0; }
      @media (prefers-reduced-motion: reduce) {
        #wanfeng-tarot-button { transition: none; }
        #wanfeng-tarot-button:active { transform: none; }
      }
    `;
    document.head.append(style);

    const button = document.createElement("button");
    button.id = "wanfeng-tarot-button";
    button.type = "button";
    button.setAttribute("aria-expanded", "false");
    const icon = document.createElement("span");
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = "✦";
    button.append(icon, "抽牌");

    const table = document.createElement("aside");
    table.id = "wanfeng-tarot-dialog";
    table.hidden = true;
    table.setAttribute("aria-label", "晚风塔罗牌桌");
    button.setAttribute("aria-controls", table.id);
    const tablePath = "/static/wanfeng-tarot/index.html";
    let opener = button;
    let frame;
    let sourcePane;
    let sourceInput;
    let sourceUrl;
    let sourceId;
    let newChat;
    let pendingTurn;
    let openedEntry;
    const completedTurns = new Map();

    function historyEntry() {
      return window.navigation?.currentEntry?.key ?? history.state?.["sveltekit:history"];
    }

    function composer() {
      if (location.pathname !== "/" && !/^\/c\/[^/]+\/?$/.test(location.pathname)) return null;
      const container = document.getElementById("message-input-container");
      const model = container?.querySelector("#model-selector-model-button");
      return model?.textContent.trim() === "晚风" ? container : null;
    }

    function sameChat() {
      return sourceInput && sourceUrl === location.href && sourceInput === composer()?.querySelector("#chat-input")
        && sourceId === sourcePane.dataset.chatId;
    }

    function keepFirstTurn() {
      // First save updates the URL, pane id and editor in separate reactive steps.
      // A navigation to a different thread creates a different history entry.
      if (!newChat || !sourcePane.isConnected || newChat.entry !== historyEntry()) return false;
      const model = sourcePane.querySelector("#model-selector-model-button")?.textContent.trim();
      if (model && model !== "晚风") return false;
      const id = sourcePane.dataset.chatId;
      const saved = /^\/c\/([^/]+)\/?$/.exec(location.pathname);
      if (sourceUrl !== location.href && (!saved || (id && saved[1] !== id))) return false;
      const input = composer()?.querySelector("#chat-input");
      if (sourceId && id !== sourceId) return false;
      if (input && sourcePane.contains(input) && id
          && (saved?.[1] === id || (sourceUrl === location.href && id.startsWith("temporary:")))) {
        sourceInput = input;
        sourceId = id;
        sourceUrl = location.href;
        if (input !== newChat.originalInput) newChat = null;
      }
      return true;
    }

    function sizeTable() {
      if (table.hidden || !sourcePane) return;
      const {width, height} = sourcePane.getBoundingClientRect();
      const side = width >= 800;
      sourcePane.style.setProperty("--wanfeng-table-width", Math.round(Math.min(440, width * .38)) + "px");
      sourcePane.style.setProperty("--wanfeng-table-height", Math.round(Math.min(272, height * .35)) + "px");
      sourcePane.dataset.wanfengTable = side ? "side" : "top";
    }

    const sizeObserver = new ResizeObserver(sizeTable);

    function closeGame(focusTarget) {
      if (table.hidden) return;
      table.hidden = true;
      sizeObserver.disconnect();
      delete sourcePane.dataset.wanfengTable;
      sourcePane.style.removeProperty("--wanfeng-table-width");
      sourcePane.style.removeProperty("--wanfeng-table-height");
      button.setAttribute("aria-expanded", "false");
      if (focusTarget?.isConnected) focusTarget.focus({preventScroll: true});
      opener = button;
    }

    function discardGame() {
      closeGame();
      frame?.remove();
      table.remove();
      frame = sourceInput = sourcePane = newChat = pendingTurn = null;
      sourceUrl = sourceId = null;
      completedTurns.clear();
    }

    function openGame(trigger) {
      const input = composer()?.querySelector("#chat-input");
      const pane = input?.closest("[data-main-chat-pane]");
      if (!pane) return false;
      if (frame && !sameChat() && !keepFirstTurn()) discardGame();
      if (!table.hidden) return true;
      opener = trigger;
      if (!frame) {
        sourcePane = pane;
        sourceInput = input;
        sourceUrl = location.href;
        sourceId = pane.dataset.chatId;
        const entry = historyEntry();
        if (location.pathname === "/" && !sourceId && entry != null) newChat = {entry, originalInput: input};
        frame = document.createElement("iframe");
        frame.title = "晚风塔罗牌桌";
        frame.src = tablePath + "?embedded=1&live=1";
        frame.referrerPolicy = "no-referrer";
        // Mount once in the persistent pane. Moving a live iframe reloads its document.
        pane.append(table);
        table.append(frame);
      } else {
        frame.contentWindow.postMessage({type: "wanfeng-tarot:resume"}, location.origin);
      }
      table.hidden = false;
      button.setAttribute("aria-expanded", "true");
      sizeTable();
      sizeObserver.observe(pane, {box: "border-box"});
      return true;
    }

    button.addEventListener("click", () => table.hidden ? openGame(button) : closeGame(button));
    document.addEventListener("click", (event) => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey
          || event.shiftKey || event.altKey) return;
      const link = event.target.closest?.("a[href]:not([download])");
      if (link?.href !== location.origin + tablePath && link?.href !== location.origin + "/?model=wanfeng&tarot=1") return;
      const pane = link.closest("[data-main-chat-pane]");
      if (!pane?.contains(composer()) || !openGame(link)) return;
      event.preventDefault();
      event.stopPropagation();
    }, true);

    function isBlank(editor) {
      const doc = editor.state.doc;
      return doc.childCount === 1 && doc.firstChild.type.name === "paragraph" && doc.firstChild.content.size === 0;
    }

    function appendCard(editor, text) {
      const end = editor.state.doc.content.size;
      const paragraphs = text.split("\n").map((line) => ({
        type: "paragraph", content: line ? [{type: "text", text: line}] : [],
      }));
      return editor.commands.insertContentAt({from: isBlank(editor) ? 0 : end, to: end}, paragraphs);
    }

    function activeOptions(container, input) {
      // File/image chips and @model overrides precede the editor wrapper in WebUI.
      if (!container.firstElementChild?.contains(input)) return true;
      const controls = container.querySelector("#input-menu-button")?.closest(".self-end.flex.items-center")?.nextElementSibling;
      if (controls?.querySelector('[aria-pressed=true], [aria-label="Available Tools"], [aria-label="可用工具"]')) return true;
      // Narrow toolbars can hide selected tools. WebUI keeps those choices in its per-chat draft.
      try {
        const key = sourceId ? "chat-input-" + sourceId : "chat-input";
        const draft = JSON.parse(sessionStorage.getItem(key) || "{}");
        // The selected skills are the model's configured companion skills, used on every turn.
        return Boolean(draft.selectedToolIds?.length || draft.selectedFilterIds?.length ||
          draft.webSearchEnabled || draft.codeInterpreterEnabled || draft.imageGenerationEnabled || draft.videoGenerationEnabled);
      } catch {
        return true;
      }
    }

    function isStreaming(container) {
      // The stop glyph identifies the native action independently of the UI language.
      return !!container.querySelector('button[aria-label="Stop"], button[aria-label="停止"], button svg path[d^="M2.25 12c0-5.385"]');
    }

    const nextPaint = () => new Promise((resolve) => requestAnimationFrame(resolve));

    async function submitTurn(request, text) {
      if (!sameChat()) return "busy";
      const input = sourceInput;
      const editor = input.editor;
      const container = composer();
      if (!editor?.isEditable || editor.isDestroyed || container.closest("[inert]")) return "error";
      if (isStreaming(container)) return "busy";
      const hadDraft = !isBlank(editor) || activeOptions(container, input)
        || !!container.querySelector("#send-message-button:not(:disabled)");
      if (!appendCard(editor, text)) return "error";
      request.inserted = true;
      // Preserve any draft, attachments or tool choices for the user's own Send.
      if (hadDraft) return "draft";
      await nextPaint();
      if (table.hidden || frame !== request.frame || !sameChat() || editor.isDestroyed) return "draft";
      const doc = editor.state.doc;
      const send = container.querySelector("#send-message-button");
      if (doc.textBetween(0, doc.content.size, "\n") !== text || activeOptions(container, input)
          || !send?.form || send.disabled || container.closest("[inert]") || isStreaming(container)) return "draft";
      send.click();
      await nextPaint();
      // The native handler clears accepted messages. For validation/defer, leave the edit intact.
      return editor.isDestroyed || isBlank(editor) || editor.state.doc !== doc ? "sent" : "draft";
    }

    function reply(target, id, status) {
      target.postMessage({type: "wanfeng-tarot:turn-result", id, status}, location.origin);
    }

    async function receiveTurn(target, id, text) {
      if (typeof id !== "string" || !/^[\w-]{1,80}$/.test(id)) return;
      if (completedTurns.has(id)) return reply(target, id, completedTurns.get(id));
      if (pendingTurn) {
        if (pendingTurn.id !== id) reply(target, id, "busy");
        return;
      }
      const request = {id, frame, inserted: false};
      pendingTurn = request;
      let status = "error";
      try {
        if (validText(text)) status = await submitTurn(request, text);
      } catch {
        // If insertion succeeded, a retry must not duplicate that editable message.
        if (request.inserted) status = "draft";
      }
      if (pendingTurn !== request) return;
      pendingTurn = null;
      if (status === "sent" || status === "draft") completedTurns.set(id, status);
      reply(target, id, status);
    }

    function validText(text) {
      return typeof text === "string" && text.length <= 1500 && text.startsWith("【晚风塔罗】\n");
    }

    window.addEventListener("message", (event) => {
      if (table.hidden || !frame || event.origin !== location.origin || event.source !== frame.contentWindow) return;
      if (!sameChat() && !keepFirstTurn()) {
        discardGame();
        return;
      }
      const {type, text, id} = event.data || {};
      if (type === "wanfeng-tarot:close") {
        closeGame(opener);
      } else if (type === "wanfeng-tarot:turn") {
        void receiveTurn(event.source, id, text);
      } else if (type === "wanfeng-tarot:choose" && sameChat()) {
        let ok = false;
        try {
          ok = validText(text) && sourceInput.editor?.isEditable && appendCard(sourceInput.editor, text);
        } catch {
          // The legacy card page offers a copyable reading.
        }
        event.source.postMessage({type: "wanfeng-tarot:result", ok: !!ok}, location.origin);
        if (ok) closeGame(sourceInput);
      }
    });

    function refresh() {
      const container = composer();
      const toolbar = container?.querySelector("#input-menu-button")?.closest(".self-end.flex.items-center");
      if (toolbar && container.querySelector("#chat-input")) {
        if (button.parentElement !== toolbar) toolbar.append(button);
      } else {
        button.remove();
      }
      // WebUI's first submit can briefly restore SvelteKit's original query. Consume
      // that copy before comparing chat identity, even midway through an editor remount.
      const url = new URL(location.href);
      const entry = historyEntry();
      let autoOpen = false;
      if (url.searchParams.get("tarot") === "1") {
        url.searchParams.delete("tarot");
        const alreadyOpened = openedEntry?.entry === entry && openedEntry?.url === url.href;
        if (alreadyOpened || (toolbar && container.querySelector("#chat-input"))) {
          history.replaceState(history.state, "", url);
          autoOpen = !alreadyOpened;
          openedEntry = {entry, url: url.href};
        }
      }
      if (frame && !sameChat() && !keepFirstTurn()) discardGame();
      if (autoOpen) openGame(button);
    }
    // Svelte replaces the composer when navigating between chats or changing models.
    let pending = false;
    function scheduleRefresh() {
      if (pending) return;
      pending = true;
      requestAnimationFrame(() => {
        pending = false;
        refresh();
      });
    }
    new MutationObserver(scheduleRefresh).observe(document.body, {
      childList: true, subtree: true, characterData: true, attributeFilter: ["data-chat-id"],
    });
    window.addEventListener("popstate", scheduleRefresh);
    refresh();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", install, {once: true});
  else install();
})();
