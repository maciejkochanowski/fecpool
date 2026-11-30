# Data used by the validation

`pig_epg_fischer2024.csv`: faecal egg counts of individual pigs on German
outdoor and free-range farms, one row per animal and parasite, with the farm
and age group (`group`), the parasite and the eggs per gram (`epg`). FLOTAC,
10 g of faeces, both chambers read, so one egg counted is 1 EPG; first visit
of each farm and age group.

Source: Fischer HRM et al. 2024, Porcine Health Management 10:33,
https://doi.org/10.1186/s40813-024-00384-8; data at
https://doi.org/10.6084/m9.figshare.27012388, licence CC BY 4.0. The file is
the pig part of `validation/literature/data/herds.csv` of mcmaster-epg 1.1.0,
where its preparation from the published file is described.
