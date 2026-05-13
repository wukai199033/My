import { defineStore } from 'pinia';
import type { UserAddress, UserAddressPayload } from '../types';
import { storefrontApi } from '../api';

export const useAddressStore = defineStore('user-address', {
  state: () => ({
    items: [] as UserAddress[],
    defaultAddress: null as UserAddress | null,
    loading: false,
  }),
  getters: {
    addressCount: (state) => state.items.length,
  },
  actions: {
    async fetchAddresses() {
      this.loading = true;
      try {
        this.items = await storefrontApi.listAddresses();
        this.defaultAddress = this.items.find((item) => item.is_default) || null;
      } finally {
        this.loading = false;
      }
      return this.items;
    },
    async fetchDefaultAddress() {
      this.defaultAddress = await storefrontApi.getDefaultAddress();
      if (this.defaultAddress && !this.items.find((item) => item.id === this.defaultAddress?.id)) {
        await this.fetchAddresses();
      }
      return this.defaultAddress;
    },
    async saveAddress(payload: UserAddressPayload, addressId?: number) {
      let savedAddress: UserAddress;
      if (addressId) {
        savedAddress = await storefrontApi.updateAddress(addressId, payload);
      } else {
        savedAddress = await storefrontApi.createAddress(payload);
      }
      await this.fetchAddresses();
      return this.items.find((item) => item.id === savedAddress.id) || savedAddress;
    },
    async deleteAddress(addressId: number) {
      this.items = await storefrontApi.deleteAddress(addressId);
      this.defaultAddress = this.items.find((item) => item.is_default) || null;
    },
    async setDefault(addressId: number) {
      await storefrontApi.setDefaultAddress(addressId);
      await this.fetchAddresses();
    },
  },
});
