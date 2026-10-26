const fields = ['name', 'category_id', 'platform_id', 'description', 'specifications',
  'price', 'discount_price', 'stock', 'is_used'];

function normalized(key, value) {
  if (['platform_id', 'discount_price'].includes(key) && (value == null || value === '')) return null;
  if (['price', 'discount_price', 'stock', 'category_id', 'platform_id'].includes(key)) return Number(value);
  if (['description', 'specifications'].includes(key)) return value || null;
  return value;
}

export function productChanges(original, edited) {
  return Object.fromEntries(fields.filter(key => normalized(key, original[key]) !== normalized(key, edited[key]))
    .map(key => [key, normalized(key, edited[key])]));
}
