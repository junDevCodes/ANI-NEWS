import {
  userProfileQueryOptions,
  userQueryKeys,
} from "@/entities/user/api/userQueries";
import { fetchUserProfile, updateUserProfile } from "@/entities/user/api/userApi";
import { queryClient } from "@/shared/api/queryClient";
import { getApiErrorMessage } from "@/shared/api/client";
import { defineStore } from "pinia";
import { computed, ref } from "vue";
import type { ProfileResponse } from "./types";

export const useProfileStore = defineStore("profile", () => {
  const profile = ref<ProfileResponse | null>(null);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  const displayName = computed(() => profile.value?.data?.nickname ?? null);
  const profileImageUrl = computed(() => null);
  const isAdmin = computed(() => profile.value?.data?.role === "admin");

  async function loadProfile(): Promise<void> {
    isLoading.value = true;
    error.value = null;

    try {
      const data = await queryClient.fetchQuery(userProfileQueryOptions());
      profile.value = data;
    } catch (err) {
      error.value = getApiErrorMessage(err);
      profile.value = null;
    } finally {
      isLoading.value = false;
    }
  }

  async function updateNickname(newNickname: string): Promise<void> {
    if (!profile.value) {
      return;
    }

    const trimmed = newNickname.trim();
    if (!trimmed) {
      error.value = "닉네임을 입력해주세요.";
      return;
    }

    isLoading.value = true;
    error.value = null;

    try {
      profile.value = await updateUserProfile({ nickname: trimmed });
      queryClient.setQueryData(userQueryKeys.profile(), profile.value);
    } catch (err) {
      error.value = getApiErrorMessage(err);
    } finally {
      isLoading.value = false;
    }
  }

  function reset(): void {
    profile.value = null;
    isLoading.value = false;
    error.value = null;
  }

  return {
    data: profile,
    profile,
    displayName,
    profileImageUrl,
    isAdmin,
    isLoading,
    error,
    loadProfile,
    updateNickname,
    reset,
  };
});
