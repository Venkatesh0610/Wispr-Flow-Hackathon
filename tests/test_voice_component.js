const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const componentPath = path.join(
    __dirname,
    "..",
    "components",
    "voice_input",
    "index.html"
);
const html = fs.readFileSync(componentPath, "utf8");
const script = html.match(/<script>([\s\S]*)<\/script>/)[1];

class Element {
    constructor(id) {
        this.id = id;
        this.value = "";
        this.listeners = {};
        this.classList = {
            add() {},
            remove() {},
            toggle() {}
        };
        this.isConnected = true;
        this.disabled = false;
        this.readOnly = false;
        this.currentTime = 0;
        this.style = {};
    }

    addEventListener(name, callback) {
        this.listeners[name] = callback;
    }

    focus() {
        document.activeElement = this;
    }

    setSelectionRange() {}
    getBoundingClientRect() {
        return { left: 0, top: 0, width: 200, height: 100 };
    }
    click() {}
    pause() {}
}

function makeHarness(initialText = "") {
    let clock = 0;
    let nextTimerId = 1;
    const timers = new Map();
    const messages = [];
    const elements = {};
    const windowListeners = {};

    [
        "root",
        "aiView",
        "candidateView",
        "questionAudio",
        "aiStatus",
        "playBtn",
        "answer",
        "submitBtn",
        "status",
        "statusText",
        "count"
    ].forEach((id) => {
        elements[id] = new Element(id);
    });

    const document = {
        activeElement: null,
        getElementById(id) {
            return elements[id];
        },
        addEventListener() {}
    };
    elements.answer.focus = () => {
        document.activeElement = elements.answer;
    };

    function addTimer(callback, delay, interval = 0) {
        const id = nextTimerId++;
        timers.set(id, { callback, due: clock + Number(delay), interval });
        return id;
    }

    function clearTimer(id) {
        timers.delete(id);
    }

    function advance(milliseconds) {
        const end = clock + milliseconds;
        while (true) {
            let selectedId = null;
            let selected = null;
            for (const [id, timer] of timers) {
                if (timer.due <= end && (!selected || timer.due < selected.due)) {
                    selectedId = id;
                    selected = timer;
                }
            }
            if (!selected) {
                break;
            }
            clock = selected.due;
            if (selected.interval) {
                selected.due += selected.interval;
            } else {
                timers.delete(selectedId);
            }
            selected.callback();
        }
        clock = end;
    }

    const window = {
        parent: { postMessage: (message) => messages.push(message) },
        addEventListener(name, callback) {
            windowListeners[name] = callback;
        },
        requestAnimationFrame(callback) {
            callback();
        },
        focus() {},
        speechSynthesis: undefined
    };

    const context = {
        window,
        document,
        setTimeout: (callback, delay) => addTimer(callback, delay),
        clearTimeout: clearTimer,
        setInterval: (callback, delay) => addTimer(callback, delay, Number(delay)),
        clearInterval: clearTimer,
        requestAnimationFrame: (callback) => callback(),
        Date,
        Math,
        PointerEvent: class {},
        MouseEvent: class {}
    };
    vm.runInNewContext(script, context);
    windowListeners.message({
        data: {
            type: "streamlit:render",
            args: {
                mode: "candidate",
                idle_seconds: 5,
                initial_text: initialText
            }
        }
    });

    return { advance, elements, messages };
}

function submittedEvents(messages) {
    return messages.filter(
        (message) =>
            message.type === "streamlit:setComponentValue" &&
            message.value &&
            message.value.event === "answer_submitted"
    );
}

{
    const harness = makeHarness();
    const answer = harness.elements.answer;
    answer.value = "A dictated answer";
    answer.listeners.input();

    harness.advance(4999);
    assert.equal(submittedEvents(harness.messages).length, 0);

    harness.advance(1);
    const submitted = submittedEvents(harness.messages);
    assert.equal(submitted.length, 1);
    assert.equal(submitted[0].value.text, "A dictated answer");
}

{
    const harness = makeHarness();
    const answer = harness.elements.answer;
    answer.value = "A typed answer";
    answer.listeners.input();
    harness.elements.submitBtn.listeners.click();

    const submitted = submittedEvents(harness.messages);
    assert.equal(submitted.length, 1);
    assert.equal(submitted[0].value.text, "A typed answer");
}

{
    const harness = makeHarness("Retry this answer");
    harness.advance(5000);
    const submitted = submittedEvents(harness.messages);
    assert.equal(submitted.length, 1);
    assert.equal(submitted[0].value.text, "Retry this answer");
}

console.log("Voice component auto-submit and manual-submit checks passed");
