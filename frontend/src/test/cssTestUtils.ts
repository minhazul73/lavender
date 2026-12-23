export type RgbColor = [number, number, number];

const DISABLED_ANIMATION_TOKENS = new Set([
  'none',
  'initial',
  'inherit',
  'unset',
  'revert',
  'revert-layer',
]);

export function stripComments(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, (match) =>
    '\n'.repeat((match.match(/\n/g) ?? []).length)
  );
}

export function hexToRgb(hex: string): RgbColor {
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

export function blendRgba(
  fg: [number, number, number, number],
  bg: RgbColor
): RgbColor {
  const alpha = fg[3];
  return [
    Math.round(fg[0] * alpha + bg[0] * (1 - alpha)),
    Math.round(fg[1] * alpha + bg[1] * (1 - alpha)),
    Math.round(fg[2] * alpha + bg[2] * (1 - alpha)),
  ];
}

export function relativeLuminance([r, g, b]: RgbColor): number {
  const channel = (value: number): number => {
    const norm = value / 255;
    return norm <= 0.03928 ? norm / 12.92 : Math.pow((norm + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrastRatio(fg: RgbColor, bg: RgbColor): number {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

export function parseColor(value: string, backdrop: RgbColor): RgbColor {
  if (/^#[0-9a-fA-F]{3,6}$/.test(value)) return hexToRgb(value);
  const rgbaMatch =
    /^rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([\d.]+)\s*\)$/.exec(value);
  if (rgbaMatch) {
    return blendRgba(
      [
        Number(rgbaMatch[1]),
        Number(rgbaMatch[2]),
        Number(rgbaMatch[3]),
        Number(rgbaMatch[4]),
      ],
      backdrop
    );
  }
  throw new Error(`Unsupported color format: ${value}`);
}

export function extractRootVars(css: string): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const match of stripComments(css).matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) {
    vars[match[1]] = match[2].trim();
  }
  return vars;
}

export function resolveCssVar(value: string, vars: Record<string, string>): string {
  let current = value.trim();
  for (let i = 0; i < 5; i += 1) {
    const match = /^var\(\s*(--[\w-]+)(?:\s*,\s*([^)]+))?\s*\)$/.exec(current);
    if (!match) break;
    current = (vars[match[1]] ?? match[2] ?? '').trim();
  }
  return current;
}

function splitTopLevelCommas(input: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let start = 0;
  for (let i = 0; i < input.length; i += 1) {
    if (input[i] === '(') depth += 1;
    else if (input[i] === ')') depth = Math.max(0, depth - 1);
    else if (input[i] === ',' && depth === 0) {
      parts.push(input.slice(start, i).trim());
      start = i + 1;
    }
  }
  parts.push(input.slice(start).trim());
  return parts.filter(Boolean);
}

export function classifyReducedMotionMedia(header: string): {
  allowsMotion: boolean;
  reducesMotion: boolean;
} {
  const queryList = header.replace(/^@media\b/i, '').trim();
  const alternatives = splitTopLevelCommas(queryList).map((q) => q.toLowerCase());

  const requiresNoPreference = (alt: string): boolean => {
    const isNegated = /^not\b/.test(alt);
    const hasNoPref = /\(\s*prefers-reduced-motion\s*:\s*no-preference\s*\)/.test(alt);
    const hasReduce = /\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)/.test(alt);
    return (!isNegated && hasNoPref && !hasReduce) || (isNegated && hasReduce && !hasNoPref);
  };

  const matchesReduce = (alt: string): boolean => {
    const isNegated = /^not\b/.test(alt);
    const hasNoPref = /\(\s*prefers-reduced-motion\s*:\s*no-preference\s*\)/.test(alt);
    const hasReduce = /\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)/.test(alt);
    return (!isNegated && hasReduce) || (isNegated && hasNoPref);
  };

  return {
    allowsMotion: alternatives.length > 0 && alternatives.every(requiresNoPreference),
    reducesMotion: alternatives.some(matchesReduce),
  };
}

export function findEnabledAnimation(body: string): string | null {
  for (const rawDecl of body.split(';')) {
    const colonIdx = rawDecl.indexOf(':');
    if (colonIdx === -1) continue;
    const prop = rawDecl.slice(0, colonIdx).trim().toLowerCase();
    const val = rawDecl
      .slice(colonIdx + 1)
      .replace(/\s*!important\s*$/i, '')
      .trim()
      .toLowerCase();

    if (prop === 'animation') {
      for (const item of splitTopLevelCommas(val)) {
        const tokens = item.split(/\s+/).filter(Boolean);
        const disabled =
          tokens.length === 1 && DISABLED_ANIMATION_TOKENS.has(tokens[0]);
        if (!disabled) return `${prop}: ${val}`;
      }
    } else if (prop === 'animation-name') {
      for (const name of splitTopLevelCommas(val)) {
        if (!DISABLED_ANIMATION_TOKENS.has(name)) return `${prop}: ${val}`;
      }
    }
  }
  return null;
}

export function collectRuleDeclarations(
  css: string,
  targetSelector: string
): Record<string, string> {
  const clean = stripComments(css);
  const decls: Record<string, string> = {};
  let found = false;

  for (const match of clean.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const selectors = match[1]
      .split(',')
      .map((sel) => sel.trim().replace(/\s+/g, ' '));
    if (!selectors.includes(targetSelector)) continue;
    found = true;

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
  }

  if (!found) {
    throw new Error(`Selector "${targetSelector}" not found`);
  }
  return decls;
}
