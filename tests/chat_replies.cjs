// Offline DOM regression for Open WebUI 0.13.5. With Playwright and Chromium
// available locally, run node tests/chat_replies.cjs. No WebUI server needed.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const source = fs.readFileSync(path.join(__dirname, "../openwebui/tarot/chat-replies.js"), "utf8");
const thought = `<div id="" class="w-full space-y-2">
  <button aria-expanded="true">思考过程</button>
  <div><div class="markdown-prose"><p>内部内容</p></div></div></div>`;
const tool = `<div id="chat-detail-1-tool-call" class="w-full space-y-2">
  <div role="button" aria-expanded="false"><span title="view_skill">Reading skill</span></div></div>`;
const group = `<div id="chat-detail-group-0" class="w-full min-w-0">
  <div><div role="button" aria-expanded="true"><span title="已分析 view_skill">Read skill</span></div></div>
  <div>${thought}${tool}</div></div>`;
const cursor = '<div><span class="animate-cursor-pulse" style="display:inline-block;width:2px;height:14px"></span></div>';
const row = (id, content) => `<div id="message-${id}">
  <img class="assistant-message-profile-image" src="about:blank?id=${id}">
  <span id="response-message-model-name">晚风</span>
  <div class="chat-assistant"><div>已恢复记忆</div>
    <div id="response-content-container"><div>${content}</div></div>
  </div></div>`;

async function run() {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({reducedMotion: "reduce"});
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const legacy = `<div class="markdown-prose">${thought}${tool.replace("1-tool-call", "1-tc")}
      <div class="w-full space-y-2" id=""><button aria-expanded="false">补充说明</button></div>
      <p>旧回复</p></div>`;
    await page.setContent(`<main data-main-chat-pane>${row("wanfeng", legacy)}${row("other", group)}</main>`);
    // Simulate a long wait without slowing the test.
    await page.clock.install();
    await page.addScriptTag({type: "module", content: source + "\ninstallReplyDisplay(); installReplyDisplay();"});
    const message = page.locator("#message-wanfeng");
    const reply = message.locator("#response-content-container");
    const status = message.getByRole("status");
    const update = html => reply.evaluate((node, html) => {node.firstElementChild.innerHTML = html}, html);
    assert.equal(await page.locator("#wanfeng-reply-style").count(), 1);
    assert.match(await message.innerText(), /已恢复记忆\s+补充说明\s+旧回复/);
    assert.match(await page.locator("#message-other").innerText(), /内部内容/);

    await reply.evaluate((node, cursor) => {
      node.firstElementChild.innerHTML = '<div class="markdown-prose"> </div>';
      node.insertAdjacentHTML("beforeend", cursor);
    }, cursor);
    assert.equal(await status.innerText(), "在听呢");
    assert.equal(await status.locator("i").first().evaluate(el => getComputedStyle(el).animationName), "none");
    for (const content of [thought, tool, group, group.replace("group-0", "group")]) {
      await update(content);
      assert.equal((await reply.innerText()).trim(), "在听呢");
    }
    await page.clock.fastForward(60_000);
    assert.equal((await reply.innerText()).trim(), "在听呢");
    await update(group + '<div class="markdown-prose"><p>嗯，</p></div>');
    assert.equal((await reply.innerText()).trim(), "嗯，");
    assert.equal(await status.count(), 0);
    assert.equal(await reply.locator(".animate-cursor-pulse").isVisible(), true);
    await update(thought + '<div class="whitespace-pre-wrap">下一句</div>');
    assert.equal((await reply.innerText()).trim(), "下一句");

    await update(group.replace("Read skill", '<button class="tool-call-allow-button">允许</button>'));
    assert.equal((await reply.innerText()).trim(), "允许");
    await update(tool.replace("view_skill", "another_tool").replace("Reading skill", "其他工具"));
    assert.equal((await reply.innerText()).trim(), "其他工具");

    await update(thought);
    assert.equal(await status.count(), 1);
    await reply.evaluate(node => node.lastElementChild.remove());
    assert.equal(await status.count(), 0);
    await reply.evaluate(node => node.insertAdjacentHTML("beforeend", "<div>请求出错</div>"));
    assert.equal((await reply.innerText()).trim(), "请求出错");
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
