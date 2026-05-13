import { storefrontApi } from '../api';
import type { ActivePaymentConfig, StorefrontPaymentChannel } from '../types';

type SupportedActivePaymentConfig = ActivePaymentConfig & { channel: StorefrontPaymentChannel };

const PAYMENT_CHANNEL_LABELS: Record<StorefrontPaymentChannel, string> = {
  wechat_pay: '微信支付',
  alipay: '支付宝',
};

function isSupportedStorefrontPaymentChannel(channel: string): channel is StorefrontPaymentChannel {
  return channel === 'wechat_pay' || channel === 'alipay';
}

export function getPaymentChannelLabel(channel: StorefrontPaymentChannel) {
  return PAYMENT_CHANNEL_LABELS[channel];
}

export async function listSupportedActivePaymentConfigs(): Promise<SupportedActivePaymentConfig[]> {
  const configs = await storefrontApi.listActivePaymentConfigs();
  return configs.filter(
    (config): config is SupportedActivePaymentConfig => config.is_active && isSupportedStorefrontPaymentChannel(config.channel),
  );
}

async function choosePaymentChannel(configs: SupportedActivePaymentConfig[]): Promise<StorefrontPaymentChannel | null> {
  if (!configs.length) {
    uni.showToast({ title: '当前暂无可用支付方式', icon: 'none' });
    return null;
  }
  if (configs.length === 1) {
    return configs[0].channel;
  }
  const itemList = configs.map((config) => {
    const label = getPaymentChannelLabel(config.channel);
    const merchant = config.merchant_name ? ` · ${config.merchant_name}` : '';
    const sandbox = config.is_sandbox ? ' [沙箱]' : '';
    return `${label}${merchant}${sandbox}`;
  });
  return new Promise((resolve) => {
    uni.showActionSheet({
      itemList,
      success: (result) => resolve(configs[result.tapIndex]?.channel || null),
      fail: () => resolve(null),
    });
  });
}

export async function startRealtimeOrderPayment(orderId: number) {
  const configs = await listSupportedActivePaymentConfigs();
  const channel = await choosePaymentChannel(configs);
  if (!channel) {
    return null;
  }
  const payment = await storefrontApi.payOrder(orderId, channel);
  const transactionId = String(payment.credential?.out_trade_no || payment.credential?.transaction_id || '');
  if (transactionId) {
    await storefrontApi.simulatePaymentSuccess(payment.channel, transactionId);
  }
  return payment;
}
