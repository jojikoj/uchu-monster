---
slug: jaxa-certified-parts
title: JAXA認定部品の調べ方｜水晶振動子と同軸コネクタの型番・仕様書・見積り
h1: JAXA認定部品はどこで探す？ 2つの型番で仕様書を読む
description: JAXAの認定部品一覧から、日本電波工業の水晶振動子とワカ製作所の同軸アダプタを検索。認定の有効期限、周波数の表記、取付板の厚み、評価品と搭載品の違い、見積りで確認する項目まで追います。
lead: 取付板が4mm厚なら、同じJAXA認定の同軸アダプタでも末尾が「01」の品は候補に残り、「02」の品は板厚の上限を超えます。認定部品一覧で見つけた番号を個別仕様書と適用データ・シートで確かめてから、メーカーに見積りを頼みます。
checked: 2026-12-29
publish: 2026-12-29
order: -20261229
priority: 3
heading_break: JAXA認定部品は|どこで探す？
keywords: 電子部品 QPL データベース 購入 入手 調達 認定メーカー 日本電波工業 ワカ製作所 SMA コネクタ JAXA認定品 衛星 部品
teaser: 同じ品番の末尾で変わる取付板の厚さ
---

## JAXAの認定部品一覧で何を見るか

[JAXAの認定部品一覧](https://ssl.tksc.jaxa.jp/eeepitnl/parts_db/html/jp/parts_list.html)を開き、「2070/121」または「HA81-33K0」で該当する行を探します。型番が分からないときは品種やメーカー名から絞ります。Web版を開きにくい場合は[認定部品一覧表のPDF](https://ssl.tksc.jaxa.jp/eeepitnl/jp/parts/JAXA_Parts_List.pdf)でも探せます。

| 確認項目 | 水晶振動子 | 高周波同軸アダプタ |
|---|---|---|
| 部品番号 | NASDA2070/121 | J2060/HA81-33K0-* |
| 認定メーカー | [日本電波工業](/kigyo/#ndk) | [ワカ製作所](/kigyo/#waka-rf) |
| 認定番号 | JAXA-QTA-2024-11 | JAXA-QTA-2024-14 |
| 一覧の有効期限 | 2027年9月24日 | 2028年3月3日 |
| 個別仕様書 | [JAXA-QTS-2070/121D](https://ssl.tksc.jaxa.jp/eeepitnl/jp/qts/q_level_1/QA_2070_121D.pdf) | [JAXA-QTS-2060/H403A](https://ssl.tksc.jaxa.jp/eeepitnl/jp/qts/q_level_1/QA_2060_H403A.pdf) |
| 適用データ・シート | [JAXA-ADS-2070/121-131C](https://ssl.tksc.jaxa.jp/eeepitnl/jp/ads/a_level_1/AA_2070_121-131C.pdf) | [JAXA-ADS-2060/H403C](https://ssl.tksc.jaxa.jp/eeepitnl/jp/ads/a_level_1/AA_2060_H403C.pdf) |

2026年9月30日更新のPDFの5・6ページと、2026年12月29日時点のWeb版を照合しました。表の期限は認定に付いている日付です。発注できる最終日、在庫の有無、個々の衛星への搭載承認はそれぞれ別に確認します。納入時点での条件は顧客の調達仕様も参照してください。

## 4mmのパネルに付けたい。末尾は01か02か

ワカ製作所の例は両側がジャックのアダプタです。機器の壁を挟んで同軸の信号を通す場面を考えます。[個別仕様書の6ページ](https://ssl.tksc.jaxa.jp/eeepitnl/jp/qts/q_level_1/QA_2060_H403A.pdf#page=6)には、公称インピーダンス50Ω、使用周波数範囲0〜18.0GHzのほか、末尾の2桁と図面上の寸法Aが示されています。

| 部品番号 | 仕様書の寸法A | 取付箇所の板厚上限 | 板厚4mmなら |
|---|---|---|---|
| J2060/HA81-33K0-01 | 12.85±0.1mm | 5mm | 板厚条件を満たす |
| J2060/HA81-33K0-02 | 9.55±0.1mm | 3mm | 上限を1mm超える |

**寸法Aと、取り付けられる板の厚さは別の数値です。** 板厚は[適用データ・シートの表3](https://ssl.tksc.jaxa.jp/eeepitnl/jp/ads/a_level_1/AA_2060_H403C.pdf#page=9)にあります。板厚の条件が合ったら、取付穴の位置、工具が入る余裕、相手側のコネクタも図面で照合します。

[JAXAの部品に関する共通文書](https://ssl.tksc.jaxa.jp/eeepitnl/jp/qts/q_level_1/QA_2000F.pdf#page=41)は、品種別共通仕様書と個別仕様書を適用仕様書に挙げています。同軸アダプタでは、[コネクタ共通仕様書 JAXA-QTS-2060G](https://ssl.tksc.jaxa.jp/eeepitnl/jp/qts/q_level_1/QA_2060G.pdf)の表紙にも注目します。2026年9月8日にG版が制定され、同日付でF版が廃止されています。見積依頼の指定版を確認し、HA81の該当条項に変更があるかをメーカーと照合してください。

適用データ・シート（ADS）は、試験データや使い方をまとめた技術資料です。

信号の損失にも注意が要ります。[この個別仕様書の8ページ](https://ssl.tksc.jaxa.jp/eeepitnl/jp/qts/q_level_1/QA_2060_H403A.pdf#page=8)では、電圧定在波比（VSWR）や高周波挿入損失は適用外です。また、[適用データ・シートの図5・6](https://ssl.tksc.jaxa.jp/eeepitnl/jp/ads/a_level_1/AA_2060_H403C.pdf#page=11)の参考データには「HA84」と、ここで調べている「HA81」と異なる表記があります。図がどの品番に対応するかはメーカーに照会します。システム側で損失の上限が決まっているなら、使う周波数と要求値を添え、どのデータを提出してもらえるかを確かめます。

## 水晶振動子は公称周波数まで伝える

日本電波工業の水晶振動子NASDA2070/121は、[個別仕様書の表1](https://ssl.tksc.jaxa.jp/eeepitnl/jp/qts/q_level_1/QA_2070_121D.pdf#page=5)で、周波数範囲が5.0〜20.0MHz、負荷容量が30±0.5pF、動作温度範囲が−55〜＋105℃です。公称10MHzなら範囲内ですが、25MHzならこの番号から選べません。

周波数を表す記号では小数点の位置にMを入れます。[共通仕様書の表記例](https://ssl.tksc.jaxa.jp/eeepitnl/jp/qts/q_level_1/QA_2070A.pdf#page=6)では10MHzの下限が「10M00000」、個別仕様書の範囲の上限は「20M000000」と、Mの後の桁数に違いがあります。ゼロの数を推定して発注せず、「公称10.00000MHzを希望」と添え、正式な注文番号を照会するのが確実です。

[日本電波工業の宇宙向け製品ページ](https://www.ndk.com/jp/products/application/space/space_newspace.html)には宇宙用認定品のほか、ニュースペース向けに推奨する製品も掲載されています。水晶振動子と、発振回路を含む水晶発振器も一覧が分かれています。手元の部品表がどちらを指定しているか、先に確認します。

[HA81の2品を比較表で開く](/products/#compare=p-ha81-01+p-ha81-02)と、取付板厚と寸法Aの違いを表にして保存できます。

## 見積りでは搭載品と評価用を分ける

[ワカ製作所の案内](https://www.waka-product.com/highfrequency-category/%E5%AE%87%E5%AE%99%E7%94%A8%E5%90%8C%E8%BB%B8%E3%82%B3%E3%83%8D%E3%82%AF%E3%82%BF%EF%BC%88jaxa%E8%AA%8D%E5%AE%9A%E5%93%81%EF%BC%89/)では、認定品をFM品、出荷前検査を省略した評価用をEM品と呼んでいます。この会社の区分を例にすると、次のように目的と数を分けて照会できます。

> 衛星搭載機器の同軸接続部にJ2060/HA81-33K0-01を検討しています。板厚は4mmです。地上での組付け評価にEM品2個、搭載候補にFM品4個を予定しています。供給可能な区分、正式な部品番号、各区分の検査記録、最小発注数、単価と納期を教えてください。

これは編集部の記入例です。問い合わせ先は[ワカ製作所の製品窓口](https://www.waka-product.com/contact/)と[日本電波工業の水晶製品窓口](https://www.ndk.com/jp/contact/form-products01.html)です。認定番号の控えと一緒に、回答日と見積りの有効期限も保存します。

発注書に部品プログラム標準の指定があるときは、[JMR-012と認定部品表の違い、調達文書の6項目](/guide/jmr-012/)も参照してください。

## 最終受注のお知らせも型番で確認する

部品表を次の製造分へ引き継ぐ前に、[JAXAの技術連絡](https://ssl.tksc.jaxa.jp/eeepitnl/jp/info/history.htm)にも目を通します。一例として、[2026年8月31日付の技術連絡書](https://ssl.tksc.jaxa.jp/eeepitnl/jp/info/giren/2026SRA-016.pdf)は、一部の積層セラミックコンデンサについて受注期限を2028年3月31日としています。対象は添付の品番に限られ、ここで取り上げた振動子とアダプタには適用されません。

同じ製品名でも、末尾の仕様や改訂によって要求が変わります。[衛星部品の図面で合わせる項目](/guide/satellite-interface-standard/)も参照してください。
