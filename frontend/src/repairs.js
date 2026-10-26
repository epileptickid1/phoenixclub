export const repairLabels = {
  under_review: 'На розгляді', accepted: 'Прийнято', rejected: 'Відхилено',
  in_transit_to_center: 'У дорозі до сервісу', under_repair: 'У ремонті',
  in_transit_to_customer: 'У дорозі до клієнта', delivered: 'Доставлено', cancelled: 'Скасовано',
};
export const repairNext = {
  under_review: ['accepted', 'rejected', 'cancelled'], accepted: ['in_transit_to_center', 'cancelled'],
  in_transit_to_center: ['under_repair'], under_repair: ['in_transit_to_customer'], in_transit_to_customer: ['delivered'],
};
