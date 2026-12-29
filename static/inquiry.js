/* 下書きを端末内に留め、選んだ相手の文面だけをコピー・保存する。 */
(() => {
  "use strict";
  const {el} = Uchu;
  function compose({name,brand,kind,source,ask,criteria = []}) {
    const product = kind === "製品";
    return [
      "件名　" + name + "についてのご相談",
      "", brand + "　ご担当者様", "", "［会社名・部署・氏名］と申します。",
      "下記の条件で" + (product ? "製品の採用" : "製作・技術相談") + "を検討しています。",
      product ? "現在の供給可否と、該当する仕様書の版をお知らせいただけますか。" :
        "公開事例を拝見しました。類似の用途について、新規のご相談が可能か教えていただけますか。", "",
      (product ? "対象製品　" : "参考事例　") + name,
      "参照資料　" + source,
      ...criteria,
      "用途・使用環境　［例　地上での評価、温度範囲］",
      "数量　［試作・評価用と量産分を区別］",
      "希望納期　［時期］",
      "確認したいこと　" + ask,
      "", "ご対応が可能でしたら、概算費用と納期、提出可能な検査記録、見積りに必要な追加情報をお知らせください。",
      "よろしくお願いいたします。"
    ].join("\n");
  }
  function actions({copy,save,draft,note,select}) {
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(draft.value); note.textContent = "コピーしました。"; }
      catch { draft.focus(); draft.select(); note.textContent = "選択した文面をコピーしてください。"; }
    });
    save.addEventListener("click", () => {
      const link = el("a");
      link.href = URL.createObjectURL(new Blob(["\ufeff", draft.value], {type:"text/plain;charset=utf-8"}));
      link.download = "uchu-" + select.value + ".txt";
      document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      note.textContent = "保存用ファイルを作成しました。";
    });
  }
  Uchu.inquiry = {compose,actions};
})();
