<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { SUGGESTION_TAGS } from '@/stores/searchStore'
import { TheHeader, TheSideNav } from '@/components/layout'
import { HeroSection } from '@/components/sections'
import { SearchBox, SuggestionTags } from '@/components/ui'
import type { NavItem, SuggestionTag } from '@/types'
import { logInfo } from '@/utils/logger'

const router = useRouter()
const searchQuery = ref('')
const isSubmitting = ref(false)
const searchBoxRef = ref<InstanceType<typeof SearchBox> | null>(null)

function handleLogoClick(): void {
  router.push('/')
}

function handleNotificationClick(): void {
  logInfo('알림 패널 요청')
}

function handleSettingsClick(): void {
  router.push('/settings')
}

function handleProfileClick(): void {
  router.push('/history')
}

function handleNavigate(item: NavItem): void {
  if (item.to) {
    router.push(item.to)
  }
}

async function handleSearch(): Promise<void> {
  const normalized = searchQuery.value.trim()
  if (!normalized) {
    return
  }
  isSubmitting.value = true
  try {
    await router.push({
      name: 'Chat',
      query: {
        q: normalized,
        t: String(Date.now())
      }
    })
  } finally {
    isSubmitting.value = false
  }
  searchQuery.value = ''
  if (searchBoxRef.value && typeof searchBoxRef.value.clear === 'function') {
    searchBoxRef.value.clear()
  }
}

function handleAttachClick(): void {
  logInfo('파일 첨부 버튼 클릭')
}

function handleWebSearchClick(): void {
  logInfo('웹 검색 토글 버튼 클릭')
}

function handleVoiceClick(): void {
  logInfo('음성 입력 버튼 클릭')
}

async function handleTagClick(tag: SuggestionTag): Promise<void> {
  searchQuery.value = tag.label
  await handleSearch()
}
</script>

<template>
  <div class="mesh-bg font-sans text-slate-900 dark:text-slate-100 min-h-screen flex flex-col transition-colors duration-150 overflow-x-hidden">
    <TheHeader
      @logo-click="handleLogoClick"
      @notification-click="handleNotificationClick"
      @settings-click="handleSettingsClick"
      @profile-click="handleProfileClick"
    />

    <TheSideNav active-id="home" @navigate="handleNavigate" />

    <main class="flex-1 flex flex-col items-center justify-center px-4 sm:px-6 pt-14 pb-8 relative">
      <div class="w-full max-w-[840px] flex flex-col items-center">
        <HeroSection />
        <SearchBox
          ref="searchBoxRef"
          v-model="searchQuery"
          :is-loading="isSubmitting"
          :disabled="isSubmitting"
          @submit="handleSearch"
          @attach-click="handleAttachClick"
          @web-search-click="handleWebSearchClick"
          @voice-click="handleVoiceClick"
        />
        <SuggestionTags
          :tags="SUGGESTION_TAGS"
          :disabled="isSubmitting"
          @tag-click="handleTagClick"
        />
      </div>
    </main>
  </div>
</template>
