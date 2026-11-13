import { Ref, watchPostEffect } from "vue"

/**
 * Drives a native <dialog> from a boolean.
 *
 * showModal() throws InvalidStateError on a dialog that is already open, so both
 * directions are guarded. Modal dialogs land in the top layer, which is what makes
 * them stack correctly inside one another and escape any parent's overflow.
 *
 * Post-flush so a dialog that mounts already-open shows itself: the cart drawer is
 * mounted by the topbar when the window narrows past the rail's breakpoint, and its
 * ref is still empty while an immediate watcher runs.
 */
export function useNativeDialog(
  dialog: Ref<HTMLDialogElement | undefined>,
  isOpen: Ref<boolean>,
) {
  watchPostEffect(() => {
    const element = dialog.value
    if (!element) return
    if (isOpen.value && !element.open) element.showModal()
    if (!isOpen.value && element.open) element.close()
  })
}
