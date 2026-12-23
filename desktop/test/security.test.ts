import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { CSP, isAppUrl, resolveAsset, webLink } from '../src/security.js';

const dist = path.resolve('/srv/ui');

describe('desktop rules', () => {
  it('serves only files inside the built UI', () => {
    expect(resolveAsset(dist, 'app://ui/index.html')).toBe(path.join(dist, 'index.html'));
    expect(resolveAsset(dist, 'app://ui/')).toBe(path.join(dist, 'index.html'));
    expect(resolveAsset(dist, 'app://ui/assets/a.js')).toBe(path.join(dist, 'assets', 'a.js'));
    for (const url of [
      'app://ui/%2e%2e%2f%2e%2e%2fetc/passwd',
      'app://ui/..%2Fsecret',
      'app://other/index.html',
      'file:///etc/passwd',
      'app://ui/%',
      'not a url',
    ]) {
      expect(resolveAsset(dist, url), url).toBeNull();
    }
  });

  it('trusts only its own page', () => {
    expect(isAppUrl('app://ui/index.html')).toBe(true);
    expect(isAppUrl('app://ui.evil.example/index.html')).toBe(false);
    expect(isAppUrl('https://example.com/app://ui/')).toBe(false);
    expect(isAppUrl(undefined)).toBe(false);
  });

  it('lets only web links leave', () => {
    expect(webLink('https://jobs.example.com/1')).toBe('https://jobs.example.com/1');
    for (const url of ['file:///etc/passwd', 'javascript:alert(1)', 'smb://host/share', '']) {
      expect(webLink(url)).toBeNull();
    }
  });

  it('gives the page no network', () => {
    expect(CSP).toContain("connect-src 'none'");
    expect(CSP).not.toContain('unsafe');
  });
});
