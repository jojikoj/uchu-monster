---
slug: satellite-image-archive
title: 過去の衛星画像を無料で探す方法｜撮影日の確認・空中写真との違い
h1: 過去の衛星画像はどこで探す？ 工場用地を例に選ぶ
description: 過去の地表を調べるときに使える国土地理院の空中写真、Sentinel-2、Landsat、JAXAの検索窓口を比較。撮影日の確かめ方、60mの建物が何画素に写るかの試算、能登半島の2時点の比較を掲載しています。
lead: 工場の建物を見たいなら、まず国土地理院の空中写真で撮影日を探します。工業団地と周囲の田畑の変化を月ごとに追うならSentinel-2、広い範囲の長期変化ならLandsatが候補です。見たいものの大きさと必要な時期から選びます。
checked: 2026-12-29
publish: 2026-12-29
modified: 2027-01-01
order: -20261229
priority: 4
heading_break: 過去の衛星画像は|どこで探す？
keywords: 衛星写真 過去 航空写真 比較 無料 古い地図 年代 見方 取得 ダウンロード 解像度 能登 皆月湾 Copernicus 土地利用
jump: noto
jump_label: 能登の2時点を見比べる
teaser: 撮影日の探し方と、同じ海岸を捉えた2枚の画像
---

## 無料で見られる過去の画像を目的で選ぶ

「10年前にこの敷地に建物があったか」と「先月、造成がどこまで進んだか」では、必要な画像が違います。建物の輪郭を見分けたい場合は、人工衛星に限らず、航空機から撮った写真も候補に入れます。

| 確かめたいこと | 入口 | データを選ぶときの注意 |
|---|---|---|
| 古い建物や道路の位置 | [地理院地図](https://maps.gsi.go.jp/)で年代を切り替え、[地図・空中写真閲覧サービス](https://service.gsi.go.jp/map-photos/)で1枚ごとに確認 | 航空機の写真も含みます。最高画質でのオンライン閲覧には[無料の登録](https://service.gsi.go.jp/map-photos/app/help)が必要です。 |
| 周囲の田畑や広い造成地が変わった時期 | [Copernicus Browser](https://dataspace.copernicus.eu/browser/)でSentinel-2を選択 | [操作説明](https://documentation.dataspace.copernicus.eu/Applications/Browser.html)は無料アカウントを前提にしています。2027年1月1日の確認では[匿名での閲覧](/industry/data/#sentinel-2)もできました。分析用の取得には登録が必要です。画素の幅はバンドによって[10m・20m・60m](https://www.esa.int/articles/about-us/directorates/earth-observation-programmes/copernicus/sentinel-2/facts-and-figures)と異なります。 |
| 広域の土地利用や植生の長期変化 | 米国地質調査所（USGS）の[EarthExplorer](https://earthexplorer.usgs.gov/)でLandsatを選択 | [アーカイブからの取得は無料](https://www.usgs.gov/landsat-missions/landsat-data-access)です。[検索は登録不要、ダウンロードには無料アカウントが必要](https://www.usgs.gov/observatories/yvo/news/a-step-step-guide-accessing-satellite-images-yellowstone)です。[Landsat 8](https://www.usgs.gov/landsat-missions/landsat-8)と[9](https://www.usgs.gov/landsat-missions/landsat-9)の可視光の赤・緑・青は各30mです。 |
| 海や陸の広範囲の観測データ | [JAXAのデータ案内](https://earth.jaxa.jp/ja/data/help/index.html)と[G-Portalの利用案内](https://earth.jaxa.jp/ja/data/2503/index.html) | 「しきさい」などの中・低分解能データが中心です。個々の建物を調べる目的に合うかは、データごとに確かめます。 |

## 何年前の衛星写真まで探せるか

例えば1995年の工業団地を探す場合、[Sentinel-2の初号機](https://www.esa.int/articles/about-us/directorates/earth-observation-programmes/copernicus/sentinel-2/facts-and-figures)は2015年6月23日打ち上げなので、1995年の画像はありません。[Landsatの観測の歴史](https://www.usgs.gov/landsat-missions/landsat-satellite-missions)は1972年7月の1号機から始まります。8号の打ち上げは2013年2月、9号は2021年9月です。1995年なら、それ以前の機体の記録を調べ、センサーごとの画素の大きさを確認します。

打ち上げ日は、探している地点の撮影日とは異なります。必要な時期に観測があるか、欠測や雲で地表が隠れていないかは画像ごとに確認します。

## 撮影日が違う2枚を見比べる

下は石川県の皆月湾周辺を捉えた画像です。2022年1月10日と2024年1月17日で、海岸の曲がり角や、港の内側に見える地面の広さを比べてください。つまみを両端まで動かすと、どちらか一方を全面に表示できます。

<!--uchu:noto-->

[NASAの解説](https://science.nasa.gov/earth/earth-observatory/earthquake-lifts-the-noto-peninsula-152350/)は、2024年1月1日の能登半島地震に伴う隆起と海岸の変化を紹介しています。撮影日は約2年離れています。画像の色や海岸線の位置には潮位、波、光の当たり方なども影響します。2枚だけで個々の変化が起きた日や隆起の高さを測ることはできません。

工場の増築を調べるときも同じです。ある年の4月には建物が見えず、10月に写っていたなら、まず**4月の撮影日から10月の撮影日まで**を調べる期間にします。中間の画像や工事記録を追加し、完成日を特定できるか確かめます。雲や季節差がある長期の比較で残すべき記録項目は[NASAのテラが約27年の観測を終了](/guide/terra-image-handover/)にまとめています。

## 横60m、奥行き40mの工場は何画素に写るか

仮に、真上から見た建物の各辺が画像の縦横と平行だとします。地上で1画素が10mなら横6画素、縦4画素に相当します。30mなら横2画素、縦は約1.33画素です。屋根の端には隣の道路や地面の色が混ざりやすく、10m幅の増築を30mの画像だけで判断するのは難しくなります。

<!--uchu:resolution-->

画面で拡大しても、撮影時の情報は増えません。仮に地上の1画素が20cmの空中写真を入手できれば、同じ建物が横300画素、縦200画素に相当します。古い航空写真は場所や撮影時期で精細さが変わるので、画像の縮尺と対象物を確認します。ダウンロードした分析用バンドから植生の度合い（NDVI）を算出する場合は、計算前の換算式を[Landsat 9の換算式と表計算テスト](/guide/landsat-9-bear-river-ndvi/)で確認してください。

[自分の区画の縦横を入れて、10m・30mなどの格子で何画素分になるかを比べる](/industry/data/#size)こともできます。

## 工場用地の撮影日を探す手順

1. **位置を固定する。** 地理院地図で住所を検索し、敷地の角、隣の交差点、川の曲がり角など、年代が変わっても照合しやすい目印を控えます。
2. **年代を絞る。** [年代別の写真](https://maps.gsi.go.jp/help/intro/looklist/2-nendai.html)を開き、対象の年代を選びます。複数年にまたがる写真や年度別の表示があります。表示された年代だけでは、敷地を撮った日まで分かりません。
3. **一枚の情報を読む。** [地図・空中写真閲覧サービスの空中写真検索](https://service.gsi.go.jp/map-photos/app/map?search=photo)で同じ位置を探し、撮影年を絞ります。候補を開いて撮影年月日、整理番号、コース番号、写真番号を控えます。
4. **空白の期間を埋める。** Sentinel-2やLandsatで場所と期間を指定し、前後の画像を探します。画像全体の雲量が少なくても、目的の敷地だけに雲や影がかかることがあります。候補ごとに対象地点を拡大します。
5. **出典と判定の根拠を残す。** 撮影日時と時間帯の基準、画像の識別番号、センサー、表示したバンド、判断できた範囲を記録します。公開日やダウンロード日を撮影日と取り違えないようにします。

## 会議資料に載せる前に確認すること

- 国土地理院の画像は[利用手続の確認ページ](https://maps.gsi.go.jp/help/intro/general/tetuduki.html)で、用途に応じた手続と出典の書き方を確認します。別の機関が提供している画像もあります。
- Sentinelの画像は[データ提供元の引用案内](https://documentation.dataspace.copernicus.eu/FAQ.html)を確認します。ダウンロードしたデータをそのまま使う場合と、色の調整などをして使う場合で表記が変わります。
- Landsatの画像は[USGSのクレジットの案内](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)や、実際に画像を配布した機関の条件を確認します。NASAなどが解説用に加工した画像には作成者の表示があります。

指定した日と場所をカバーする画像が見つからないときは、[衛星画像を扱う会社](/kigyo/service/)へ、地図上の範囲、許容できる期間、見分けたい物の幅、社内利用か公表かを伝えます。過去なら既存の撮影記録を探す依頼になります。新たな撮影を発注しても過去の日付には戻れません。衛星画像の取得から解析・納品までの契約と検収の違いは[宇宙産業の構造を仕事から見る](/guide/space-market-structure/)を参照してください。

## まとめ

過去の現場や建物の変化を調べるときは、年代と解像度に合う窓口（古い建物なら国土地理院の空中写真、2015年以降の月次変化はSentinel-2、長期の変化はLandsat）を選び、対象物の幅から画素数を試算してから探します。利用前には各機関の出典表記と、対象地点に雲がかかっていないかの確認が欠かせません。
