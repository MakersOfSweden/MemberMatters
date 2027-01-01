export interface TextSegment {
  text: string;
  url: string | null;
}

// http(s) URLs, up to whitespace.
const URL = /https?:\/\/[^\s<>"']+/g;
const PUNCTUATION = '.,;:!?\'"';
const BRACKETS: Record<string, string> = { ')': '(', ']': '[', '}': '{' };

function count(text: string, char: string) {
  return text.split(char).length - 1;
}

// Leaves sentence punctuation off the end of a URL, so "see https://wiki/x."
// links https://wiki/x, and a closing bracket too unless the URL opened it, as
// in https://en.wikipedia.org/wiki/Lathe_(tool).
function trimUrl(url: string): string {
  let end = url.length;
  for (;;) {
    const last = url[end - 1];
    const opener = BRACKETS[last];
    const body = url.slice(0, end);
    if (PUNCTUATION.includes(last)) end -= 1;
    else if (opener && count(body, last) > count(body, opener)) end -= 1;
    else return body;
  }
}

// Splits text into plain and URL segments, so a template can render links
// without v-html.
export function linkifySegments(
  text: string | null | undefined
): TextSegment[] {
  if (!text) return [];

  const segments: TextSegment[] = [];
  let plainFrom = 0;
  for (const match of text.matchAll(URL)) {
    const url = trimUrl(match[0]);
    const start = match.index;
    if (start > plainFrom)
      segments.push({ text: text.slice(plainFrom, start), url: null });
    segments.push({ text: url, url });
    plainFrom = start + url.length;
  }
  if (plainFrom < text.length)
    segments.push({ text: text.slice(plainFrom), url: null });
  return segments;
}
