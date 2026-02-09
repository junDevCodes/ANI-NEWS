import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useChatStore } from '@/stores/chatStore'

vi.mock('@/services/api/chat', () => ({
  fetchChatSessions: vi.fn().mockResolvedValue([]),
  fetchChatSessionDetail: vi.fn(),
  deleteChatSession: vi.fn()
}))

function mockSSEStream(chunks: string): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(encoder.encode(chunks))
      controller.close()
    }
  })
}

describe('chatStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(localStorage.getItem).mockImplementation((key: string) => {
      if (key === 'ani-access-token') return 'token'
      return null
    })
  })

  it('외부 메시지로 새 채팅을 시작해 응답을 누적해야 한다', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        body: mockSSEStream(
          'event: session_created\ndata: {"session_id": 10, "title": "테스트"}\n\n' +
            'event: token\ndata: {"token": "안녕하세요"}\n\n' +
            'event: done\ndata: {"session_id": 10}\n\n'
        )
      })
    )

    const store = useChatStore()
    await store.sendMessageWithContent('첫 질문')

    expect(store.currentSessionId).toBe(10)
    expect(store.messages).toHaveLength(2)
    expect(store.messages[0].role).toBe('user')
    expect(store.messages[0].content).toBe('첫 질문')
    expect(store.messages[1].role).toBe('assistant')
    expect(store.messages[1].content).toContain('안녕하세요')
  })

  it('새 대화를 시작하면 현재 대화 상태를 초기화해야 한다', async () => {
    const store = useChatStore()
    store.inputMessage = '초기 메시지'
    store.currentSessionId = 99
    store.messages = [
      {
        id: 'm1',
        role: 'user',
        content: '테스트',
        timestamp: new Date().toISOString()
      }
    ]

    store.startNewChat()

    expect(store.currentSessionId).toBeNull()
    expect(store.inputMessage).toBe('')
    expect(store.messages).toHaveLength(0)
    expect(store.error).toBeNull()
    expect(store.isLoading).toBe(false)
    expect(store.isStreaming).toBe(false)
  })
})
