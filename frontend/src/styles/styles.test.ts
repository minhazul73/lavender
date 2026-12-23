import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  classifyReducedMotionMedia,
  collectRuleDeclarations,
  contrastRatio,
  extractRootVars,
  findEnabledAnimation,
  hexToRgb,
  parseColor,
  resolveCssVar,
  stripComments,
  type RgbColor,
} from '../test/cssTestUtils';

const STYLES_DIR = dirname(fileURLToPath(import.meta.url));
const CSS_FILES = readdirSync(STYLES_DIR)
  .filter((name) => name.endsWith('.css'))
  .sort();

function readStylesheet(fileName: string): string {
  return readFileSync(join(STYLES_DIR, fileName), 'utf8');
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
    const surfaces: Array<[string, RgbColor]> = [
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
      const decls = collectRuleDeclarations(readStylesheet(fileName), selector);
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
          expect(seen.has(prop), `${file} duplicate ${prop} in ${selector}`).toBe(false);
          seen.add(prop);
        }
      }
    }
  });

  it('guards every enabled animation declaration with prefers-reduced-motion', () => {
    for (const file of CSS_FILES) {
      const clean = stripComments(readStylesheet(file));
      let depth = 0;
      let mediaStack: Array<{ depth: number; allowsMotion: boolean; reducesMotion: boolean }> = [];
      let buffer = '';

      for (let i = 0; i < clean.length; i += 1) {
        const ch = clean[i];
        if (ch === '{') {
          const header = buffer.trim();
          if (/^@media\b/i.test(header)) {
            mediaStack.push({ depth, ...classifyReducedMotionMedia(header) });
          }
          depth += 1;
          buffer = '';
        } else if (ch === '}') {
          const enabled = findEnabledAnimation(buffer);
          if (enabled) {
            const underReduce = mediaStack.some((entry) => entry.reducesMotion);
            const underNoPref = mediaStack.some((entry) => entry.allowsMotion);
            expect(underReduce, `${file} enabled under reduce: ${enabled}`).toBe(false);
            expect(underNoPref, `${file} unguarded animation: ${enabled}`).toBe(true);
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

  it('rejects malformed media guards, animation lists, and overridden rules', () => {
    expect(classifyReducedMotionMedia('@media screen, (prefers-reduced-motion: no-preference)')).toEqual({
      allowsMotion: false,
      reducesMotion: false,
    });
    expect(classifyReducedMotionMedia('@media not (prefers-reduced-motion: no-preference)')).toEqual({
      allowsMotion: false,
      reducesMotion: true,
    });
    expect(findEnabledAnimation('animation: none, spin 1s;')).toBe('animation: none, spin 1s');
    expect(findEnabledAnimation('animation-name: spin; animation-duration: 1s;')).toBe('animation-name: spin');
    expect(findEnabledAnimation('animation: none;')).toBeNull();
    const merged = collectRuleDeclarations('.x { color: #fff; background: #000; } .x { color: #030712; }', '.x');
    expect(merged).toEqual({ color: '#030712', background: '#000' });
  });
});
