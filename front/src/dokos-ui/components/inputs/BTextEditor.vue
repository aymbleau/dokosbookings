<template>
  <div class="BTextEditor">
    <div class="flex items-center gap-2 BTextEditor__toolbar mt-1" v-if="!readonly">
      <BButton v-bind="buttons.Basic('bold')" />
      <BButton v-bind="buttons.Basic('italic')" />
      <BButton v-bind="buttons.Basic('underline')" />
      <BButton v-bind="buttons.Basic('list')" />
      <BButton v-bind="buttons.Image()" />
      <input type="file" accept="image/*" class="hidden" ref="imageInput" @change="uploadImage" />
    </div>
    <hr class="mt-3 mb-3" v-if="!readonly"/>
    <EditorContent class="whitespace-pre" :editor="editor" />
  </div>
</template>

<script setup lang="ts">
import Placeholder from "@tiptap/extension-placeholder";
import StarterKit from "@tiptap/starter-kit";
import Underline from "@tiptap/extension-underline";
import Image from "@tiptap/extension-image";
import { EditorContent, useEditor } from "@tiptap/vue-3";
import { onMounted, watch, ref } from "vue";
import BButton from "@/dokos-ui/components/buttons/BButton.vue";

const props = defineProps<{ autofocus?: boolean | "select", readonly?: boolean; }>();
const model = defineModel<string>();
const imageInput = ref<HTMLInputElement | null>(null);

const editor = useEditor({
  extensions: [
    StarterKit,
    Underline,
    Image,
    Placeholder.configure({
      placeholder: "Cliquez ici pour saisir une description...",
    }),
  ],
  content: model.value,
  onUpdate: ({ editor }) => {
    const html = normalizeHtml(editor.getHTML());
    model.value = html;
  },
  editable: !props.readonly
});

watch(model, (html?: string) => {
  // https://stackoverflow.com/questions/61752404/spaces-are-not-recognized-correctly-in-the-tiptap-editor/63488283#63488283
  if (html && normalizeHtml(html) !== normalizeHtml(editor.value?.getHTML() ?? "")) {
    editor.value?.commands.setContent(html);
  }
});

onMounted(() => {
  if (props.autofocus) {
    editor.value?.commands.focus();
  }
  if (props.autofocus == "select") {
    editor.value?.commands.selectAll();
  }
});

function normalizeHtml(html: string) {
  return html.replaceAll("<p></p>", "<p><br></p>");
}

async function uploadImage(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return;

  const formData = new FormData();
  formData.append("file", file, file.name);
  formData.append("is_private", "0");
  
  try {
    const response = await fetch("/api/method/upload_file", {
      method: "POST",
      body: formData,
      headers: { "X-Frappe-CSRF-Token": (window as any).csrf_token || "" },
    });
    const data = await response.json();
    if (data.message?.file_url) {
      editor.value?.chain().focus().setImage({ src: data.message.file_url }).run();
    }
  } catch (error) {
    console.error("Error uploading image:", error);
  } finally {
    if (imageInput.value) {
      imageInput.value.value = "";
    }
  }
}

const buttons = {
  Basic(key: string) {
    const active = editor.value?.isActive(key);

    let onClick;
    if (key == "list") {
      onClick = () => editor.value?.chain().focus().toggleBulletList().run();
    } else if (key == "underline") {
      onClick = () => editor.value?.chain().focus().toggleUnderline().run();
    } else {
      onClick = () => editor.value?.chain().focus().toggleMark(key).run();
    }

    return {
      size: "sm",
      theme: active ? "blue" : "gray",
      variant: active ? "solid" : "soft",
      leadingIcon: `${key}#thick`,
      onClick,
    } as const;
  },
  Image() {
    return {
      size: "sm",
      theme: "gray",
      variant: "soft",
      leadingIcon: "image#thick",
      onClick: () => {
        imageInput.value?.click();
      },
    } as const;
  },
  get bold() {
    const active = editor.value?.isActive("bold");
    return {
      size: "sm",
      theme: active ? "blue" : "gray",
      variant: active ? "solid" : "soft",
      leadingIcon: "bold#thick",
      onClick: () => editor.value?.chain().focus().toggleBold().run(),
    } as const;
  },
};
</script>

<style>
br + br.ProseMirror-trailingBreak {
  display: none;
}
.BTextEditor__toolbar {
  @apply pointer-events-none;
}
.BTextEditor__toolbar > * {
  @apply pointer-events-auto;
}

.BTextEditor :is(ul, ol, li) {
  list-style: revert;
  margin: revert;
  padding: revert;
}
.BTextEditor :is(h1, h2, h3, h4, h5, h6) {
  font-size: revert;
  font-weight: revert;
  padding: revert;
}
.BTextEditor :is(u) {
  text-decoration: revert;
}
.BTextEditor img {
  max-width: 100%;
  height: auto;
  border-radius: 0.5rem;
  margin: 1rem 0;
}
.shadow-input:has([contenteditable="false"]) {
  cursor: not-allowed;
  --input-base-shadow: inset 0 0 8px -6px currentColor;
}
</style>
