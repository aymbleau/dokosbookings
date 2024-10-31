<template>
  <EditorContent class="whitespace-pre" :editor="editor" />
</template>

<script setup lang="ts">
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { EditorContent, useEditor } from "@tiptap/vue-3";
import { onMounted, watch } from "vue";

const props = defineProps<{ autofocus: boolean }>();
const model = defineModel<string>();

const editor = useEditor({
  extensions: [
    StarterKit,
    Placeholder.configure({
      placeholder: "Cliquez ici pour saisir une description...",
    }),
  ],
  content: model.value,
  onUpdate: ({ editor }) => {
    const html = normalizeHtml(editor.getHTML());
    model.value = html;
  },
});

watch(model, (html: string) => {
  // https://stackoverflow.com/questions/61752404/spaces-are-not-recognized-correctly-in-the-tiptap-editor/63488283#63488283
  if (normalizeHtml(html) !== normalizeHtml(editor.value?.getHTML())) {
    editor.value.commands.setContent(html);
  }
});

onMounted(() => {
  if (props.autofocus) {
    editor.value.commands.focus();
  }
});

function normalizeHtml(html: string) {
  return html.replaceAll("<p></p>", "<p><br></p>");
}
</script>

<style>
br + br.ProseMirror-trailingBreak {
  display: none;
}
</style>
