<!-- Create / edit an important date (optionally yearly, optionally lunar). -->
<script lang="ts">
  import Modal from './Modal.svelte';
  import { get, post, put, del } from '../lib/api';
  import { t } from '../lib/i18n.svelte';
  import { notify } from '../lib/state.svelte';

  let { item = null, date, onclose, onsaved }: { item?: any; date: string; onclose: () => void; onsaved: () => void } = $props();

  let f = $state({
    date: item?.date ?? date, title: item?.title ?? '', note: item?.note ?? '', yearly: item?.yearly ?? false,
    lunar: item?.lunar ?? false, color: item?.color ?? 'accent', remind: (item?.remind_days_before ?? '') as string | number,
  });

  // Calendar occurrences carry the occurrence date; load the stored item so
  // editing keeps its original date (anniversary counting stays correct).
  if (item?.id) {
    get('/important-dates').then((all) => {
      const real = all.find((x: any) => x.id === item.id);
      if (real) f.date = real.date;
    });
  }

  /** Save the item. */
  async function save(e: Event) {
    e.preventDefault();
    const body = { date: f.date, title: f.title.trim(), note: f.note, yearly: f.yearly, lunar: f.yearly && f.lunar,
      color: f.color, remind_days_before: f.remind === '' ? null : Number(f.remind) };
    try {
      if (item) await put(`/important-dates/${item.id}`, body); else await post('/important-dates', body);
      notify(t('saved'));
      onsaved();
    } catch (err: any) { notify(err.message, true); }
  }

  /** Delete the item after confirmation. */
  async function remove() {
    if (!confirm(t('confirmDelete'))) return;
    await del(`/important-dates/${item.id}`);
    onsaved();
  }
</script>

<Modal title={item ? t('date.edit') : t('date.new')} {onclose}>
  <form class="stack" onsubmit={save}>
    <input bind:value={f.title} placeholder={t('date.titlePh')} required />
    <label class="field">{t('event.date')}<input type="date" bind:value={f.date} required /></label>
    <label class="row"><input type="checkbox" bind:checked={f.yearly} /> {t('date.yearly')}</label>
    {#if f.yearly}<label class="row"><input type="checkbox" bind:checked={f.lunar} /> {t('date.lunar')}</label>{/if}
    <div class="row">
      <label class="field grow">{t('date.remind')}
        <select bind:value={f.remind}>
          <option value="">{t('remind.none')}</option>
          {#each [0, 1, 3, 7, 14, 30] as n}<option value={n}>{n === 0 ? t('date.onDay') : t('date.before', { n })}</option>{/each}
        </select>
      </label>
      <label class="field grow">{t('date.color')}
        <select bind:value={f.color}>
          {#each ['accent', 'ok', 'warn', 'bad'] as c}<option value={c}>{t('color.' + c)}</option>{/each}
        </select>
      </label>
    </div>
    <label class="field">{t('note')}<textarea rows="2" bind:value={f.note}></textarea></label>
    <div class="row spread">
      {#if item}<button type="button" class="danger" onclick={remove}>{t('delete')}</button>{:else}<span></span>{/if}
      <button class="primary">{t('save')}</button>
    </div>
  </form>
</Modal>
