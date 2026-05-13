import { defineStore } from 'pinia';
import type { StoreProfile } from '../types';
import { storefrontApi } from '../api';
import { clearAuthTokens, getAccessToken, getRefreshToken, setAuthTokens } from '../utils/http';

const PROFILE_KEY = 'storefront_profile';
const DEFAULT_PASSWORD = 'Phone@12345';

function getStoredProfile(): StoreProfile | null {
  try {
    const raw = uni.getStorageSync(PROFILE_KEY) as string;
    return raw ? (JSON.parse(raw) as StoreProfile) : null;
  } catch {
    return null;
  }
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    accessToken: getAccessToken() || '',
    refreshToken: getRefreshToken() || '',
    profile: getStoredProfile() as StoreProfile | null,
  }),
  getters: {
    loggedIn: (state) => Boolean(state.accessToken),
  },
  actions: {
    completeLogin(token: { access_token: string; refresh_token: string }) {
      this.accessToken = token.access_token;
      this.refreshToken = token.refresh_token;
      setAuthTokens(token.access_token, token.refresh_token);
    },
    persistProfile(profile: StoreProfile | null) {
      this.profile = profile;
      if (profile) {
        uni.setStorageSync(PROFILE_KEY, JSON.stringify(profile));
      } else {
        uni.removeStorageSync(PROFILE_KEY);
      }
    },
    async fetchProfile() {
      if (!this.accessToken) {
        return null;
      }
      const profile = await storefrontApi.getProfile();
      this.persistProfile(profile);
      return profile;
    },
    async loginWithCredentials(username: string, password: string) {
      const token = await storefrontApi.login(username, password);
      this.completeLogin(token);
      return this.fetchProfile();
    },
    async registerAccount(payload: { username: string; email: string; phone?: string; password: string }) {
      await storefrontApi.register(payload);
      return this.loginWithCredentials(payload.email, payload.password);
    },
    async loginWithPhone(phone: string) {
      const username = `u${phone}`;
      const email = `${phone}@demo.store`;
      try {
        const token = await storefrontApi.login(email, DEFAULT_PASSWORD);
        this.completeLogin(token);
      } catch {
        await storefrontApi.register({ username, email, phone, password: DEFAULT_PASSWORD });
        const token = await storefrontApi.login(email, DEFAULT_PASSWORD);
        this.completeLogin(token);
      }
      return this.fetchProfile();
    },
    async updateProfile(payload: { username?: string; phone?: string }) {
      const profile = await storefrontApi.updateProfile(payload);
      this.persistProfile(profile);
      return profile;
    },
    logout() {
      this.accessToken = '';
      this.refreshToken = '';
      this.persistProfile(null);
      clearAuthTokens();
    },
  },
});
