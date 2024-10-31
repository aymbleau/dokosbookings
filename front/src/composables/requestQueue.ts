import { reactive, ref, watch } from "vue"

type task_t = () => Promise<any>

const active = ref<boolean>()
const queue = reactive<Array<task_t>>([])
const resolver = new WeakMap<task_t, (value: any) => void>()

export async function enqueue(task: task_t) {
  resolver.delete(task);
  queue.push(task);
  const prom = new Promise((resolve) => {
    resolver.set(task, resolve)
  })
  return prom
};

watch([active, queue], async () => {
  if (!active.value && queue.length) {
    active.value = true
    const task = queue.pop()
    const result = await task()
    resolver.get(task)?.(result)
    resolver.delete(task)
    active.value = false
  }
})
