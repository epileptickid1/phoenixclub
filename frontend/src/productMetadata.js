const STORE_TITLE = 'PhoenixClub — Ігрове обладнання та сервіс';
const STORE_DESCRIPTION = 'PhoenixClub — магазин ігрового обладнання та сервісний центр';
const PRODUCT_TAG = 'data-product-head';

function shareImage(source, origin) {
  if (!source) return null;
  try {
    const image = new URL(source, origin);
    if (['https:', 'http:'].includes(image.protocol) && !image.username && !image.password) return image.href;
  } catch {
    // A missing legacy image still allows the other metadata to load.
  }
  return null;
}

export function productMetadata(product, canonical) {
  const name = product.name.replace(/\s+/g, ' ').trim();
  const condition = product.is_used ? 'вживаний товар' : 'новий товар';
  let description = product.description?.replace(/\s+/g, ' ').trim() ||
    `${name} — ${condition} у каталозі PhoenixClub.`;
  const characters = [...description];
  if (characters.length > 160) description = characters.slice(0, 159).join('').trimEnd() + '…';
  const url = canonical || null;
  const image = shareImage(product.main_image_url || product.images?.[0]?.image_url, url || window.location.origin);
  const structured = {
    '@context': 'https://schema.org', '@type': 'Product', name, description,
    offers: {
      '@type': 'Offer', price: Number(product.discount_price ?? product.price).toFixed(2), priceCurrency: 'UAH',
      availability: `https://schema.org/${product.stock > 0 ? 'InStock' : 'OutOfStock'}`,
      itemCondition: `https://schema.org/${product.is_used ? 'UsedCondition' : 'NewCondition'}`,
    },
  };
  if (url) structured.offers.url = url;
  if (image) structured.image = [image];
  return { title: `${name} — PhoenixClub`, description, name, url, image, structured };
}

export function takeInitialProduct(id) {
  const data = document.getElementById('shop-product-data');
  if (!data) return null;
  data.remove();
  try {
    const initial = JSON.parse(data.textContent);
    if (String(initial.product.id) === String(Number(id))) return initial;
  } catch {
    // The JSON detail endpoint remains available if the boot payload cannot be read.
  }
  return null;
}

function clearTags() {
  document.head.querySelectorAll(`[${PRODUCT_TAG}]`).forEach(tag => tag.remove());
}

function appendTag(name, attributes) {
  const tag = document.createElement(name);
  tag.setAttribute(PRODUCT_TAG, '');
  for (const [key, value] of Object.entries(attributes)) tag.setAttribute(key, value);
  document.head.append(tag);
  return tag;
}

function setBaseMetadata(title, description) {
  document.title = title;
  document.head.querySelector('meta[name="description"]').content = description;
}

export function resetProductMetadata() {
  clearTags();
  setBaseMetadata(STORE_TITLE, STORE_DESCRIPTION);
}

export function applyProductMetadata(meta) {
  clearTags();
  setBaseMetadata(meta.title, meta.description);
  if (meta.url) appendTag('link', { rel: 'canonical', href: meta.url });
  appendTag('script', { type: 'application/ld+json' }).textContent = JSON.stringify(meta.structured);
  const metadata = [
    ['property', 'og:type', 'product'], ['property', 'og:site_name', 'PhoenixClub'],
    ['property', 'og:title', meta.title], ['property', 'og:description', meta.description],
    ['name', 'twitter:card', meta.image ? 'summary_large_image' : 'summary'],
    ['name', 'twitter:title', meta.title], ['name', 'twitter:description', meta.description],
  ];
  if (meta.url) metadata.push(['property', 'og:url', meta.url]);
  if (meta.image) metadata.push(
    ['property', 'og:image', meta.image], ['property', 'og:image:alt', meta.name],
    ['name', 'twitter:image', meta.image], ['name', 'twitter:image:alt', meta.name],
  );
  for (const [attribute, key, content] of metadata) appendTag('meta', { [attribute]: key, content });
}
