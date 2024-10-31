import { computed, ref } from "vue";

const mobileSidebarVisible = ref(false);

export function useBSidebarToggle() {
  return {
    get asRef() {
      return computed(() => mobileSidebarVisible.value)
    },
    get() {
      return mobileSidebarVisible.value
    },
    show() {
      mobileSidebarVisible.value = true;
    },
    hide() {
      mobileSidebarVisible.value = false;
    },
    toggle() {
      mobileSidebarVisible.value = !mobileSidebarVisible.value;
    },
  };
}