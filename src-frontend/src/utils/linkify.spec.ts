import { describe, it, expect } from 'vitest';
import { linkifySegments } from './linkify';

describe('linkifySegments', () => {
  it('splits text around links', () => {
    expect(
      linkifySegments('Induction: https://wiki.example/lathe then ask')
    ).toEqual([
      { text: 'Induction: ', url: null },
      {
        text: 'https://wiki.example/lathe',
        url: 'https://wiki.example/lathe',
      },
      { text: ' then ask', url: null },
    ]);
  });

  it('handles several links, and text that is only a link', () => {
    expect(linkifySegments('http://a.example http://b.example')).toEqual([
      { text: 'http://a.example', url: 'http://a.example' },
      { text: ' ', url: null },
      { text: 'http://b.example', url: 'http://b.example' },
    ]);
  });

  it('leaves closing punctuation out of the link', () => {
    expect(linkifySegments('(see https://wiki.example/x).')).toEqual([
      { text: '(see ', url: null },
      { text: 'https://wiki.example/x', url: 'https://wiki.example/x' },
      { text: ').', url: null },
    ]);
  });

  it('keeps a closing bracket that the link itself opened', () => {
    const url = 'https://en.wikipedia.org/wiki/Lathe_(tool)';
    expect(linkifySegments(`Manual: ${url}`)).toEqual([
      { text: 'Manual: ', url: null },
      { text: url, url },
    ]);
    expect(linkifySegments(`(Manual: ${url}).`)).toEqual([
      { text: '(Manual: ', url: null },
      { text: url, url },
      { text: ').', url: null },
    ]);
  });

  it('only links http and https', () => {
    expect(linkifySegments('javascript:alert(1) ftp://x.example')).toEqual([
      { text: 'javascript:alert(1) ftp://x.example', url: null },
    ]);
  });

  it('gives nothing for no text', () => {
    expect(linkifySegments('')).toEqual([]);
    expect(linkifySegments(null)).toEqual([]);
  });
});
