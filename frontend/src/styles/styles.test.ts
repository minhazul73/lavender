import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const STYLES_DIR = dirname(fileURLToPath(import.meta.url));
const CSS_FILES = readdirSync(STYLES_DIR)
  .filter((name) => name.endsWith('.css'))
  .sort();

function stripComments(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, (match) =>
    '\n'.repeat((match.match(/\n/g) ?? []).length)
  );
}

function readStylesheet(fileName: string): string {
  return readFileSync(join(STYLES_DIR, fileName), 'utf8');
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '');
  const expanded =
    clean.length === 3
      ? clean
          .split('')
          .map((ch) => ch + ch)
          .join('')
      : clean;
  return [
    Number.parseInt(expanded.slice(0, 2), 16),
    Number.parseInt(expanded.slice(2, 4), 16),
    Number.parseInt(expanded.slice(4, 6), 16),
  ];
}

function blendRgba(
  fg: [number, number, number, number],
  bg: [number, number, number]
): [number, number, number] {
  const alpha = fg[3];
  return [
    Math.round(fg[0] * alpha + bg[0] * (1 - alpha)),
    Math.round(fg[1] * alpha + bg[1] * (1 - alpha)),
    Math.round(fg[2] * alpha + bg[2] * (1 - alpha)),
  ];
}

function relativeLuminance([r, g, b]: [number, number, number]): number {
  const channel = (value: number): number => {
    const norm = value / 255;
    return norm <= 0.03928 ? norm / 12.92 : Math.pow((norm + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

function contrastRatio(
  fg: [number, number, number],
  bg: [number, number, number]
): number {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

function extractRootVars(css: string): Record<string, string> {
  const vars: Record<string, string> = {};
  const regex = /(--[\w-]+)\s*:\s*([^;]+);/g;
  for (const match of stripComments(css).matchAll(regex)) {
    vars[match[1]] = match[2].trim();
  }
  return vars;
}

function resolveCssVar(value: string, vars: Record<string, string>): string {
  let current = value.trim();
  for (let i = 0; i < 5; i += 1) {
    const match = /^var\(\s*(--[\w-]+)(?:\s*,\s*([^)]+))?\s*\)$/.exec(current);
    if (!match) break;
    current = (vars[match[1]] ?? match[2] ?? '').trim();
  }
  return current;
}

function getRuleDeclarations(
  fileName: string,
  targetSelector: string
): Record<string, string> {
  const clean = stripComments(readStylesheet(fileName));
  for (const match of clean.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const selectors = match[1]
      .split(',')
      .map((sel) => sel.trim().replace(/\s+/g, ' '));
    if (!selectors.includes(targetSelector)) continue;
    const decls: Record<string, string> = {};
    for (const part of match[2].split(';')) {
      const colonIdx = part.indexOf(':');
      if (colonIdx === -1) continue;
      const prop = part.slice(0, colonIdx).trim().toLowerCase();
      const val = part
        .slice(colonIdx + 1)
        .replace(/\s*!important\s*$/i, '')
        .trim();
      if (prop) decls[prop] = val;
    }
    return decls;
  }
  throw new Error(`Selector "${targetSelector}" not found in ${fileName}`);
}

function parseColor(
  value: string,
  backdrop: [number, number, number]
): [number, number, number] {
  const hexMatch = /^#[0-9a-fA-F]{3,6}$/.exec(value);
  if (hexMatch) return hexToRgb(value);
  const rgbaMatch =
    /^rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([\d.]+)\s*\)$/.exec(value);
  if (rgbaMatch) {
    return blendRgba(
      [Number(rgbaMatch[1]), Number(rgbaMatch[2]), Number(rgbaMatch[3]), Number(rgbaMatch[4])],
      backdrop
    );
  }
  throw new Error(`Unsupported color format: ${value}`);
}

describe('stylesheet accessibility and hygiene', () => {
  it('keeps braces balanced across all stylesheets', () => {
    for (const file of CSS_FILES) {
      const clean = stripComments(readStylesheet(file));
      let depth = 0;
      for (let i = 0; i < clean.length; i += 1) {
        if (clean[i] === '{') {
          depth += 1;
        } else if (clean[i] === '}') {
          expect(depth, `${file} unexpected closing brace at index ${i}`).toBeGreaterThan(0);
          depth -= 1;
        }
      }
      expect(depth, `${file} unclosed braces`).toBe(0);
    }
  });

  it('meets WCAG AA contrast ratio for all text palette tokens', () => {
    const vars = extractRootVars(readStylesheet('variables.css'));
    const primaryBg = hexToRgb(vars['--bg-primary']);
    const surfaces: Array<[string, [number, number, number]]> = [
      ['--bg-base', hexToRgb(vars['--bg-base'])],
      ['--bg-primary', primaryBg],
      ['--bg-secondary', hexToRgb(vars['--bg-secondary'])],
      ['--bg-card', parseColor(vars['--bg-card'], primaryBg)],
      ['--bg-elevated', parseColor(vars['--bg-elevated'], primaryBg)],
      ['--bg-input', parseColor(vars['--bg-input'], primaryBg)],
    ];
    for (const token of ['--text-primary', '--text-secondary', '--text-muted', '--text-dim']) {
      const fg = hexToRgb(vars[token]);
      for (const [surfaceName, bg] of surfaces) {
        expect(contrastRatio(fg, bg), `${token} on ${surfaceName}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it('meets WCAG AA contrast for accent badges and interactive states', () => {
    const vars = extractRootVars(readStylesheet('variables.css'));
    const cardBg = hexToRgb(vars['--bg-secondary']);
    const checks: Array<[string, string]> = [
      ['live.css', '.filter-pill.active'],
      ['live.css', '.batt-volt-range'],
      ['components.css', '.btn-danger:hover:not(:disabled)'],
      ['components.css', '.badge.system'],
      ['live.css', '.dns-provider-badge.provider-google'],
      ['live.css', '#sse-status.disconnected'],
    ];
    for (const [fileName, selector] of checks) {
      const decls = getRuleDeclarations(fileName, selector);
      const fgRaw = resolveCssVar(decls.color ?? '', vars);
      const bgToken = decls.background ?? decls['background-color'];
      const bgRaw = bgToken ? resolveCssVar(bgToken, vars) : vars['--bg-secondary'];
      const bg = parseColor(bgRaw, cardBg);
      const fg = parseColor(fgRaw, bg);
      expect(contrastRatio(fg, bg), `${fileName} ${selector}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it('avoids generic transition-all declarations and tokens', () => {
    for (const file of CSS_FILES) {
      const clean = stripComments(readStylesheet(file));
      expect(clean, file).not.toMatch(/transition[^;{}]*:[^;{}]*\ball\b/i);
    }
  });

  it('avoids deprecated word-break: break-word declarations', () => {
    for (const file of CSS_FILES) {
      const clean = stripComments(readStylesheet(file));
      expect(clean, file).not.toMatch(/word-break\s*:\s*break-word/);
    }
  });

  it('avoids stray semicolons, empty rulesets, and duplicate declarations', () => {
    for (const file of CSS_FILES) {
      const clean = stripComments(readStylesheet(file));
      expect(clean, `${file} stray semicolon`).not.toMatch(/(?:^|\{|;|\})\s*;/m);

      for (const match of clean.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
        const selector = match[1].trim().replace(/\s+/g, ' ');
        const body = match[2].trim();
        expect(body.length, `${file} empty block ${selector}`).toBeGreaterThan(0);

        const seen = new Set<string>();
        for (const decl of body.split(';')) {
          const trimmed = decl.trim();
          const colonIdx = trimmed.indexOf(':');
          if (!trimmed || colonIdx === -1) continue;
          const prop = trimmed.slice(0, colonIdx).trim().toLowerCase();
          expect(seen.has(prop), `${file} duplicate ${prop} in ${selector}`).toBe(
            false
          );
          seen.add(prop);
        }
      }
    }
  });

  it('guards every animation declaration with prefers-reduced-motion', () => {
    for (const file of CSS_FILES) {
      const clean = stripComments(readStylesheet(file));
      let depth = 0;
      let mediaStack: Array<{ depth: number; allowsMotion: boolean; reducesMotion: boolean }> = [];
      let buffer = '';

      for (let i = 0; i < clean.length; i += 1) {
        const ch = clean[i];
        if (ch === '{') {
          const header = buffer.trim();
          if (header.startsWith('@media')) {
            mediaStack.push({
              depth,
              allowsMotion: /prefers-reduced-motion\s*:\s*no-preference/i.test(header),
              reducesMotion: /prefers-reduced-motion\s*:\s*reduce/i.test(header),
            });
          }
          depth += 1;
          buffer = '';
        } else if (ch === '}') {
          if (/\banimation\s*:(?!\s*none\b)/.test(buffer)) {
            const underReduce = mediaStack.some((entry) => entry.reducesMotion);
            const underNoPref = mediaStack.some((entry) => entry.allowsMotion);
            expect(underReduce, `${file} animation enabled under reduce: ${buffer.trim()}`).toBe(false);
            expect(underNoPref, `${file} unguarded animation: ${buffer.trim()}`).toBe(true);
          }
          depth -= 1;
          mediaStack = mediaStack.filter((entry) => entry.depth < depth);
          buffer = '';
        } else {
          buffer += ch;
        }
      }
    }
  });
});
