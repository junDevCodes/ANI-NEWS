import { ref } from "vue";

export function useChatUI() {
  const isMobileSidebarOpen = ref(false);

  function toggleMobileSidebar(): void {
    isMobileSidebarOpen.value = !isMobileSidebarOpen.value;
  }

  function closeMobileSidebar(): void {
    isMobileSidebarOpen.value = false;
  }

  return {
    isMobileSidebarOpen,
    toggleMobileSidebar,
    closeMobileSidebar,
  };
}
