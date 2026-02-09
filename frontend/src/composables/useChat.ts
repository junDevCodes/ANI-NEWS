/**
 * 채팅 관리 Composable
 * ChatPage 전용 로직을 제공한다.
 */
import { computed, ref, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chatStore'
import { SUGGESTION_TAGS } from '@/stores/searchStore'
import type { ChatSession, SuggestionTag } from '@/types'

export function useChat() {
  const chatStore = useChatStore()
  const route = useRoute()
  const router = useRouter()

  const isMobileSidebarOpen = ref(false)
  const lastBootstrapKey = ref('')

  const inputMessage = computed({
    get: () => chatStore.inputMessage,
    set: (value: string) => { chatStore.inputMessage = value }
  })

  const messages = computed(() => chatStore.messages)
  const sessions = computed(() => chatStore.sessions)
  const currentSessionId = computed(() => chatStore.currentSessionId)
  const streamingContent = computed(() => chatStore.streamingContent)
  const streamingReferences = computed(() => chatStore.streamingReferences)
  const isLoading = computed(() => chatStore.isLoading)
  const isStreaming = computed(() => chatStore.isStreaming)
  const isSessionsLoading = computed(() => chatStore.isSessionsLoading)
  const error = computed(() => chatStore.error)
  const canSend = computed(() => chatStore.canSend)
  const hasMessages = computed(() => chatStore.hasMessages)
  const isBusy = computed(() => chatStore.isBusy)
  const suggestionTags: SuggestionTag[] = SUGGESTION_TAGS

  async function handleSend(): Promise<void> {
    if (!canSend.value) return
    await chatStore.sendMessage()
  }

  async function handleTagClick(tag: SuggestionTag): Promise<void> {
    chatStore.inputMessage = tag.label
    await chatStore.sendMessage()
  }

  async function handleSelectSession(session: ChatSession): Promise<void> {
    isMobileSidebarOpen.value = false
    await chatStore.loadSession(session.id)
  }

  async function handleDeleteSession(session: ChatSession): Promise<void> {
    await chatStore.removeSession(session.id)
  }

  function handleNewChat(): void {
    isMobileSidebarOpen.value = false
    chatStore.startNewChat()
  }

  function toggleMobileSidebar(): void {
    isMobileSidebarOpen.value = !isMobileSidebarOpen.value
  }

  function closeMobileSidebar(): void {
    isMobileSidebarOpen.value = false
  }

  async function bootstrapFromRouteQuery(): Promise<void> {
    const queryValue = route.query.q
    if (typeof queryValue !== 'string') return

    const message = queryValue.trim()
    if (!message) return

    const routeToken = typeof route.query.t === 'string' ? route.query.t : ''
    const currentKey = `${message}::${routeToken}`
    if (lastBootstrapKey.value === currentKey) return
    lastBootstrapKey.value = currentKey

    chatStore.startNewChat()
    await chatStore.sendMessageWithContent(message)

    const nextQuery = { ...route.query }
    delete nextQuery.q
    delete nextQuery.t
    await router.replace({ query: nextQuery })
  }

  onMounted(() => {
    void chatStore.loadSessions()
    void bootstrapFromRouteQuery()
  })

  onUnmounted(() => {
    chatStore.abort()
  })

  watch(
    () => route.query.t,
    () => {
      void bootstrapFromRouteQuery()
    }
  )

  return {
    isMobileSidebarOpen,
    inputMessage,
    messages,
    sessions,
    currentSessionId,
    streamingContent,
    streamingReferences,
    isLoading,
    isStreaming,
    isSessionsLoading,
    error,
    canSend,
    hasMessages,
    isBusy,
    suggestionTags,
    handleSend,
    handleTagClick,
    handleSelectSession,
    handleDeleteSession,
    handleNewChat,
    toggleMobileSidebar,
    closeMobileSidebar
  }
}
