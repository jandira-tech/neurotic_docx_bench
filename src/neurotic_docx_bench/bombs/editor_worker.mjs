// The edition's worker already accepts one document or pair over its message port.
import { Worker } from "node:worker_threads";

const [driver, mode, policy, out, ...inputs] = process.argv.slice(2);
const worker = new Worker(driver, { workerData: { mode, bestEffort: policy === "best-effort" } });
worker.on("message", async (message) => {
    if (message.ready) {
        worker.postMessage({ inputs, out });
        return;
    }
    if (!message.ok) {
        console.error(message.error);
        process.exitCode = 1;
    }
    await worker.terminate();
});
