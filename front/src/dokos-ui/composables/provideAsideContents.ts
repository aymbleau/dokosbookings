import { shallowRef } from "vue";

export const _asideContentsComponent = shallowRef();

export function provideAsideContents(component) {
  _asideContentsComponent.value = component
}
