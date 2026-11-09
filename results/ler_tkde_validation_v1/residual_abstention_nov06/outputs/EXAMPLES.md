# Examples (deterministic: three per stage, lowest SHA-256 of cohort|dataset|id)

For qualitative inspection only; not a random or representative sample.

## Support absent: more than two passages missing

* cohort 101, musique/4hop, class B, `4hop2__161602_426860_88460_63559`: When was Burma's name changed to that of the country on the natural boundary between the country that hosted the tournament and the country where That Dam is from? | gold: 1235 | missing from E0: 3 | rejected answer: - | whole pool answered: True
* cohort 102, musique/4hop, class B, `4hop2__161602_426860_88460_126088`: Who was in charge in the country that is the natural boundary between the country that hosted the tournament and the country where That Dam is located? | gold: Thein Sein | missing from E0: 3 | rejected answer: - | whole pool answered: False
* cohort 103, musique/4hop, class B, `4hop1__88342_75218_128008_54974`: What is the longest home run hit in the league where the team with the most games in the series after which the MLB MVP is awarded plays? | gold: about 575 feet | missing from E0: 3 | rejected answer: - | whole pool answered: False

## Support absent: selection miss (at most two missing)

* cohort 103, musique/4hop, class B, `4hop1__131002_53706_795904_580996`: What city shares a border with the city where a person went to work during the gold rush in the state where the Shakespeare Bridge is located? | gold: Rio Linda | missing from E0: 2 | rejected answer: - | whole pool answered: False
* cohort 102, musique/3hop, class B, `3hop1__715607_792411_51423`: What is the name of the castle in the city where the performer of A Collection 1984–1989 was born? | gold: Casa Loma | missing from E0: 2 | rejected answer: - | whole pool answered: False
* cohort 103, musique/4hop, class B, `4hop3__700962_88460_30152_20999`: How were the same people who the Somali Muslim Ajuran Empire declared independence from expelled from the natural boundary between Thailand and the country where Ban Pakpo is found? | gold: The dynasty regrouped and defeated the Portuguese | missing from E0: 2 | rejected answer: - | whole pool answered: False

## Support selected but beyond the 1,800-character display

* cohort 101, 2wiki/compositional, class A, `6ee6201a0bdc11eba7f7acde48001122`: Where was the place of death of Humphrey Stafford, Earl Of Stafford's father? | gold: Northampton | missing from E0: 0 | rejected answer: - | whole pool answered: False
* cohort 101, 2wiki/compositional, class A, `990dabb40bdd11eba7f7acde48001122`: Where was the place of death of Arthur Macarthur Iv's father? | gold: D.C. | missing from E0: 0 | rejected answer: - | whole pool answered: False
* cohort 101, 2wiki/compositional, class A, `24eb62980bde11eba7f7acde48001122`: Where was the place of burial of Cleophis's husband? | gold: Alexandria | missing from E0: 0 | rejected answer: - | whole pool answered: False

## Support visible: reader wrote NOT_FOUND on both attempts

* cohort 102, 2wiki/compositional, class A, `6f30776c0bde11eba7f7acde48001122`: When did John Beaufort, Marquess Of Dorset's father die? | gold: 22 May 1455 | missing from E0: 0 | rejected answer: - | whole pool answered: False
* cohort 103, 2wiki/compositional, class A, `87b40b6a0bdd11eba7f7acde48001122`: Which country the composer of film Paparazzi: Eye In The Dark is from? | gold: Ghanaian | missing from E0: 0 | rejected answer: - | whole pool answered: False
* cohort 101, 2wiki/compositional, class A, `38050e100bde11eba7f7acde48001122`: Where was the place of death of Muqan Qaghan's father? | gold: Turkic Khaganate | missing from E0: 0 | rejected answer: - | whole pool answered: False

## Support visible: answer failed the P1 lexical check

* cohort 102, 2wiki/compositional, class B, `f6a2a90c0bdb11eba7f7acde48001122`: Where does Maria Haraldsdotter's father work at? | gold: Varangian Guard | missing from E0: 1 | rejected answer: King of Norway / Varangian Guard | whole pool answered: False
* cohort 102, musique/3hop, class B, `3hop1__77966_91191_156667`: Who was the spouse of the first convert to the faith that is the most common religion in Lebanon? | gold: Khawlah bint Ja'far | missing from E0: 1 | rejected answer: Fatimah or Khawlah bint Ja'far | whole pool answered: False
* cohort 101, musique/4hop, class B, `4hop3__673447_132409_223216_35031`: Among the top five largest urban areas in the state Infest's performers were formed, what is the ranking of the city Pathology was formed in? | gold: third-largest | missing from E0: 2 | rejected answer: 3rd | whole pool answered: True

## Support visible: output had no answer line

* cohort 101, 2wiki/inference, class A, `7a2249120bb011ebab90acde48001122`: Who is the paternal grandfather of Anton Fredrik Klaveness (1903–1981)? | gold: Anton Fredrik Klaveness | missing from E0: 0 | rejected answer: Support: | whole pool answered: False
* cohort 101, 2wiki/inference, class A, `2ef233a40baf11ebab90acde48001122`: Who is David Miliband's mother? | gold: Marion Kozak | missing from E0: 0 | rejected answer: Support: | whole pool answered: False
* cohort 103, 2wiki/compositional, class A, `3617c14e0bdc11eba7f7acde48001122`: What is the date of birth of Mohammed Bin Nawwaf Bin Abdulaziz's father? | gold: 16 August 1932 | missing from E0: 0 | rejected answer: Support: | whole pool answered: False
