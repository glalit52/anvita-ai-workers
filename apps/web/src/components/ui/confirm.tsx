"use client";
import { useState } from "react";
import { create } from "zustand";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "./dialog";
import { Button } from "./button";
import { Input } from "./input";

interface ConfirmOptions {
  title: string;
  description?: string;
  confirmLabel?: string;
  danger?: boolean;
  /** Ask for a line of text (a reason, a name to type) instead of a plain yes/no. */
  input?: { label: string; placeholder?: string; minLength?: number; mustEqual?: string };
}

const useConfirmStore = create<{ opts: ConfirmOptions | null; resolve: ((v: string | null) => void) | null }>(() => ({ opts: null, resolve: null }));

/** Promise-based confirmation dialog: `if (await confirm({...})) doIt()`. */
export function confirm(opts: Omit<ConfirmOptions, "input">) {
  return new Promise<boolean>((resolve) => useConfirmStore.setState({ opts, resolve: (v) => resolve(v !== null) }));
}

/** Like `confirm`, but asks for text: resolves to what was typed, or null if cancelled. */
export function ask(opts: ConfirmOptions & { input: NonNullable<ConfirmOptions["input"]> }) {
  return new Promise<string | null>((resolve) => useConfirmStore.setState({ opts, resolve }));
}

export function ConfirmHost() {
  const { opts, resolve } = useConfirmStore();
  const [value, setValue] = useState("");
  const close = (v: string | null) => {
    resolve?.(v);
    setValue("");
    useConfirmStore.setState({ opts: null, resolve: null });
  };
  const inp = opts?.input;
  const ok = !inp || (inp.mustEqual !== undefined ? value === inp.mustEqual : value.trim().length >= (inp.minLength ?? 1));
  return (
    <Dialog open={!!opts} onOpenChange={(o) => !o && close(null)}>
      <DialogContent className="max-w-md">
        <DialogTitle>{opts?.title}</DialogTitle>
        {opts?.description && <DialogDescription className="mt-2">{opts.description}</DialogDescription>}
        {inp && (
          <form
            className="mt-4 grid gap-1.5"
            onSubmit={(e) => {
              e.preventDefault();
              if (ok) close(value.trim());
            }}
          >
            <label className="text-[12.5px] font-medium" htmlFor="confirm-input">
              {inp.label}
            </label>
            <Input id="confirm-input" autoFocus value={value} placeholder={inp.placeholder} onChange={(e) => setValue(e.target.value)} />
          </form>
        )}
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => close(null)}>
            Cancel
          </Button>
          <Button variant={opts?.danger ? "danger" : "default"} disabled={!ok} onClick={() => close(inp ? value.trim() : "")} autoFocus={!inp}>
            {opts?.confirmLabel ?? "Confirm"}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
