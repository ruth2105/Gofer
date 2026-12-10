import { createHash } from 'node:crypto';

const FEED_URL = 'https://www.eacea.ec.europa.eu/node/253/rss_en';
const CATALOGUE_URL = 'https://www.eacea.ec.europa.eu/scholarships/erasmus-mundus-catalogue_en';
const MAX_FEED_BYTES = 2 * 1024 * 1024;
const MAX_ITEMS = 200;

export type ErasmusMundusProgram = {
  id: string;
  slug: string;
  title: string;
  description: string;
  programUrl: string;
  catalogueUrl: string;
  updatedAt: string;
};

function decodeXml(value: string): string {
  return value
    .replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1')
    .replace(/&#x([0-9a-f]+);/gi, (_, code: string) =>
      String.fromCodePoint(Number.parseInt(code, 16)))
    .replace(/&#([0-9]+);/g, (_, code: string) =>
      String.fromCodePoint(Number.parseInt(code, 10)))
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&amp;/g, '&');
}

function readTag(xml: string, name: string): string {
  const escapedName = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = xml.match(new RegExp(
    `<(?:[\\w.-]+:)?${escapedName}(?:\\s[^>]*)?>([\\s\\S]*?)<\\/(?:[\\w.-]+:)?${escapedName}\\s*>`,
    'i',
  ));
  return match?.[1] ? decodeXml(match[1]).trim() : '';
}

function stripMarkup(value: string): string {
  return value
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function slugify(value: string): string {
  const slug = value
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 100);
  return slug || 'erasmus-mundus-programme';
}

function safeHttpsUrl(value: string): string {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' ? url.toString() : '';
  } catch {
    return '';
  }
}

export async function getErasmusMundusCatalogue(): Promise<ErasmusMundusProgram[]> {
  const response = await fetch(FEED_URL, {
    headers: { Accept: 'application/rss+xml, application/xml, text/xml' },
    signal: AbortSignal.timeout(12_000),
    next: { revalidate: 3600 },
  });
  if (!response.ok) {
    throw new Error(`EACEA catalogue feed returned HTTP ${response.status}.`);
  }

  const declaredLength = Number(response.headers.get('content-length') || 0);
  if (declaredLength > MAX_FEED_BYTES) {
    throw new Error('EACEA catalogue feed exceeded the permitted size.');
  }

  const xml = await response.text();
  if (Buffer.byteLength(xml, 'utf8') > MAX_FEED_BYTES) {
    throw new Error('EACEA catalogue feed exceeded the permitted size.');
  }
  if (/<!DOCTYPE|<!ENTITY/i.test(xml)) {
    throw new Error('EACEA catalogue feed contains unsupported XML declarations.');
  }

  const items = [...xml.matchAll(/<item(?:\s[^>]*)?>([\s\S]*?)<\/item>/gi)];
  if (items.length > MAX_ITEMS) {
    throw new Error('EACEA catalogue feed exceeded the permitted item count.');
  }

  const programs: ErasmusMundusProgram[] = [];
  const seenSlugs = new Set<string>();
  for (const [, item] of items) {
    const title = stripMarkup(readTag(item, 'title'));
    const programUrl = safeHttpsUrl(readTag(item, 'link'));
    const catalogueUrl = safeHttpsUrl(readTag(item, 'id')) || CATALOGUE_URL;
    if (!title || !programUrl) continue;

    const slugBase = slugify(title);
    const slug = seenSlugs.has(slugBase)
      ? `${slugBase}-${createHash('sha1').update(programUrl).digest('hex').slice(0, 8)}`
      : slugBase;
    seenSlugs.add(slug);

    const sourceDescription = stripMarkup(readTag(item, 'description'));
    const notes = (
      'EACEA catalogue entry only. Scholarship funding and application dates vary by programme; '
      + 'some listed programmes do not offer an Erasmus Mundus scholarship. Confirm current '
      + 'eligibility, funding, and deadlines on the programme website.'
    );

    const publishedDate = Date.parse(readTag(item, 'pubDate'));
    programs.push({
      id: createHash('sha256').update(programUrl).digest('hex').slice(0, 32),
      slug,
      title,
      description: [sourceDescription, notes].filter(Boolean).join('\n\n'),
      programUrl,
      catalogueUrl,
      updatedAt: Number.isNaN(publishedDate)
        ? new Date().toISOString()
        : new Date(publishedDate).toISOString(),
    });
  }

  return programs;
}

export const erasmusCatalogueUrl = CATALOGUE_URL;
