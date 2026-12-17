/** Local SDK. Create one instance per package and reuse it across batches. */
export type Query = Readonly<{
    csv: string;
    id: string;
    on: string;
    cut: string;
}>;
export type Result = {
    ok: true;
    receipt: string;
} | {
    ok: false;
    error: string;
};
export type Info = Readonly<{
    protocol: "cr-batch/1";
    sha256: string;
    editions: number;
    boundaries: number;
}>;
export declare class Policy {
    #private;
    readonly info: Info;
    constructor(module: WebAssembly.Module, source: string);
    batch(queries: readonly Query[]): Result[];
    run(query: Query): string;
    verify(query: Query, claim: string): boolean;
    changes(): string;
    close(): void;
}
