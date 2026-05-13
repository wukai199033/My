import type { Order } from '../types';

export type OrderFilterKey =
  | ''
  | 'pending_payment'
  | 'pending_shipment'
  | 'pending_receipt'
  | 'pending_review'
  | 'cancelled';

export const ORDER_FILTER_TABS: Array<{ label: string; value: OrderFilterKey }> = [
  { label: '全部', value: '' },
  { label: '待支付', value: 'pending_payment' },
  { label: '待发货', value: 'pending_shipment' },
  { label: '待收货', value: 'pending_receipt' },
  { label: '待评价', value: 'pending_review' },
  { label: '已取消', value: 'cancelled' },
];

const ORDER_FILTER_ALIASES: Record<string, OrderFilterKey> = {
  pending: 'pending_payment',
  paid: 'pending_shipment',
  shipped: 'pending_receipt',
  review: 'pending_review',
  completed: 'pending_review',
  cancelled: 'cancelled',
};

export function normalizeOrderFilter(value?: string | null): OrderFilterKey {
  const normalized = String(value || '').trim();
  if (!normalized) {
    return '';
  }
  if (normalized in ORDER_FILTER_ALIASES) {
    return ORDER_FILTER_ALIASES[normalized];
  }
  return ORDER_FILTER_TABS.some((item) => item.value === normalized) ? (normalized as OrderFilterKey) : '';
}

export function formatOrderStatus(status?: string) {
  const map: Record<string, string> = {
    pending: '待处理',
    paid: '已支付',
    shipped: '已发货',
    completed: '已完成',
    cancelled: '已取消',
    closed: '已关闭',
    refunded: '已退款',
  };
  return map[status || ''] || '状态未知';
}

export function formatPaymentStatus(status?: string) {
  const map: Record<string, string> = {
    pending: '待支付',
    success: '支付成功',
    failed: '支付失败',
    refund: '已退款',
  };
  return map[status || ''] || '状态未知';
}

export function formatShippingStatus(status?: string) {
  const map: Record<string, string> = {
    unshipped: '待发货',
    shipped: '配送中',
    received: '已签收',
  };
  return map[status || ''] || '状态未知';
}

export function statusLabel(order: Order) {
  if (order.business_type === 'points_exchange') {
    const exchangeMap: Record<string, string> = {
      pending: order.payment_status === 'pending' ? '待支付' : '待处理',
      paid: '处理中',
      shipped: '已发货',
      completed: '已完成',
      closed: '已取消',
      refunded: '已退款',
    };
    return exchangeMap[order.status || ''] || '兑换处理中';
  }
  if (order.status === 'cancelled') return '已取消';
  if (order.status === 'closed') return '已关闭';
  if (order.status === 'refunded' || order.payment_status === 'refund') return '已退款';
  if (order.status === 'completed') return '已完成';
  if (order.payment_status === 'pending' && order.status === 'pending') return '待付款';
  if (order.status === 'paid' && order.payment_status === 'success') return '待收货';
  if (order.status === 'shipped' && order.payment_status === 'success') return '已发货';
  return formatOrderStatus(order.status);
}

export function statusTone(order: Order) {
  const label = statusLabel(order);
  if (label.includes('待付')) return 'amber';
  if (label.includes('待发') || label.includes('待收')) return 'blue';
  if (label.includes('完成') || label.includes('签收')) return 'green';
  if (label.includes('取消') || label.includes('关闭') || label.includes('退款')) return 'gray';
  return 'gray';
}

export function matchesOrderFilter(order: Order, filter: OrderFilterKey) {
  if (order.business_type === 'points_exchange') {
    switch (filter) {
      case 'pending_payment':
        return order.status === 'pending' && order.payment_status === 'pending';
      case 'pending_shipment':
        return (order.status === 'pending' && order.payment_status === 'success') || order.status === 'paid';
      case 'pending_receipt':
        return order.status === 'shipped';
      case 'pending_review':
        return order.status === 'completed';
      case 'cancelled':
        return order.status === 'closed';
      default:
        return true;
    }
  }
  switch (filter) {
    case 'pending_payment':
      return order.status === 'pending' && order.payment_status === 'pending';
    case 'pending_shipment':
      return order.status === 'paid' && order.payment_status === 'success' && order.shipping_status === 'unshipped';
    case 'pending_receipt':
      return order.payment_status === 'success' && (order.status === 'paid' || order.status === 'shipped');
    case 'pending_review':
      return order.status === 'completed';
    case 'cancelled':
      return order.status === 'closed';
    default:
      return true;
  }
}

export function orderStatusHint(order: Order) {
  if (order.business_type === 'points_exchange') {
    if (order.status === 'pending' && order.payment_status === 'success') {
      return '兑换申请已提交，商家正在确认库存并准备发货';
    }
    if (order.status === 'paid') {
      return '兑换订单处理中，请留意后续发货通知';
    }
    if (order.status === 'shipped') {
      return '兑换商品已发出，请注意查收';
    }
    if (order.status === 'completed') {
      return '兑换订单已完成';
    }
  }
  if (order.status === 'paid' && order.payment_status === 'success') {
    return '商家正在备货中';
  }
  if (order.status === 'shipped' && order.payment_status === 'success') {
    return '商品已发出，请注意查收';
  }
  if (order.status === 'completed') {
    return '订单已完成，可前往评价或申请售后';
  }
  return '';
}

export function maskPhone(phone?: string | null) {
  const value = String(phone || '').trim();
  if (!value) return '';
  if (value.length < 7) return value;
  return `${value.slice(0, 3)}****${value.slice(-4)}`;
}

export function maskAddress(address?: string | null) {
  const value = String(address || '').trim();
  if (!value) return '';
  if (value.length <= 8) return `${value.slice(0, 2)}****${value.slice(-2)}`;
  const start = Math.min(6, Math.max(2, Math.floor(value.length / 4)));
  const end = Math.max(start + 4, value.length - 4);
  return `${value.slice(0, start)}****${value.slice(end)}`;
}

export function formatOrderDeliveryRecipient(order: Pick<Order, 'delivery_contact' | 'delivery_phone'>) {
  return [order.delivery_contact, maskPhone(order.delivery_phone)].filter(Boolean).join(' ');
}

export function formatOrderDeliveryAddress(
  order: Pick<Order, 'delivery_province' | 'delivery_city' | 'delivery_district' | 'delivery_detail'>,
) {
  const address = [order.delivery_province, order.delivery_city, order.delivery_district, order.delivery_detail].filter(Boolean).join('');
  return maskAddress(address);
}
