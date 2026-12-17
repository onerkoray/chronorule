const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", { fatal: true });
export class Policy {
    info;
    #api;
    constructor(module, source) {
        if (WebAssembly.Module.imports(module).length)
            throw Error("unexpected_import");
        this.#api = new WebAssembly.Instance(module, {})
            .exports;
        if (source.length === 0)
            throw Error("syntax");
        const info = JSON.parse(this.#exchange(source));
        if (info.protocol !== "cr-batch/1")
            throw Error("handshake");
        this.info = Object.freeze(info);
    }
    #exchange(text) {
        const api = this.#api;
        if (!api)
            throw Error("closed");
        const bytes = encoder.encode(text);
        if (bytes.length > 4194304)
            throw Error("request_limit");
        const p = api.cr_reserve(bytes.length);
        if (!p)
            throw Error("request_limit");
        new Uint8Array(api.memory.buffer, p, bytes.length).set(bytes);
        const status = api.cr_invoke();
        const raw = decoder.decode(new Uint8Array(api.memory.buffer, api.cr_output(), api.cr_length()));
        if (status !== 0)
            throw Error(raw);
        return raw;
    }
    batch(queries) {
        if (queries.length > 256)
            throw Error("batch_limit");
        const payload = JSON.stringify(queries.map((q) => [q.csv, q.id, q.on, q.cut]));
        const rows = JSON.parse(this.#exchange(payload));
        if (!Array.isArray(rows) || rows.length !== queries.length)
            throw Error("protocol");
        return rows.map(([kind, value]) => {
            if (kind === "ok")
                return { ok: true, receipt: value };
            if (kind === "error")
                return { ok: false, error: value };
            throw Error("protocol");
        });
    }
    run(query) {
        const row = this.batch([query])[0];
        if (!row.ok)
            throw Error(row.error);
        return row.receipt;
    }
    verify(query, claim) {
        return this.run(query) === claim;
    }
    changes() {
        return this.#exchange(JSON.stringify("changes"));
    }
    close() {
        this.#api = null;
    }
}
